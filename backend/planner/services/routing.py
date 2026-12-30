"""Finds three different truck routes.

Valhalla is asked first because it has a truck profile that uses the vehicle's weight. Its
public server refuses very long trips, so those fall back to OSRM, which only knows cars.
When a service returns fewer than three routes, extra ones are found by driving through a
point to either side of the main route.
"""

import logging
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace

from django.core.cache import cache

from .errors import PlannerError, UpstreamError
from .geo import (
    Point,
    cumulative,
    decode_polyline,
    distance,
    offset_point,
    point_at,
    sample,
    simplify,
)
from .http import request_json

logger = logging.getLogger(__name__)

VALHALLA_URL = "https://valhalla1.openstreetmap.de/route"
OSRM_URL = "https://router.project-osrm.org/route/v1/driving/"
ROUTE_COUNT = 3
MAX_OVERLAP = 0.80  # routes sharing more of their path than this count as the same
MAX_SLOWDOWN = 1.6  # a detour may take at most this many times the fastest route
# Where to look for more routes: how far along the main one, and how far to each side of it.
# Both are shares of the trip. Later pairs are only tried while routes are still missing.
DETOURS = ((0.5, 0.12), (0.5, 0.22), (0.7, 0.12), (0.3, 0.12), (0.5, 0.07), (0.3, 0.22))
MAIN_ROADS = {"min_road_class": "primary"}
EMPTY_TRUCK_LB = 35_000
LB_PER_TONNE = 2204.62
ROUTE_CACHE_SECONDS = 6 * 3600
INCOMPLETE_CACHE_SECONDS = 300  # a missing route may only mean that the service was busy
OUTLINE_TOLERANCE_MI = 0.03


@dataclass(frozen=True)
class Route:
    points: list[Point]
    miles: list[float]  # distance travelled at each point
    seconds: list[float]  # driving time at each point
    roads: list[str]
    truck_profile: bool
    outline: list[int] = field(default_factory=list)  # points needed to draw it on a map

    @property
    def total_miles(self) -> float:
        return self.miles[-1]

    @property
    def total_seconds(self) -> float:
        return self.seconds[-1]


class TripTooLong(Exception):
    pass


def road_name(name: str) -> str:
    """Writes "I 45 South" and "South Interstate 45" the same way, as I-45."""
    name = re.sub(r"^(North|South|East|West) |( (North|South|East|West))+$", "", name)
    name = re.sub(r"^Interstate ", "I ", name)
    name = re.sub(r"^([A-Z]{1,2}) (\d+)", r"\1-\2", name)
    # Lanes beside a highway go by the highway's own name. "US-30 Truck" is a road of its own.
    return re.sub(
        r"^(\S+-\d+) (Frontage Road|Service Road|TEXpress|Toll)$|^(I-\d+) Truck$", r"\1\3", name
    )


def main_roads(names: Counter) -> list[str]:
    """The three longest numbered highways, or the longest named road if there are none."""
    ranked = [name for name, _ in names.most_common()]
    return [name for name in ranked if re.match(r"[A-Z]{1,2}-\d", name)][:3] or ranked[:1]


def _build(points, step_indexes, step_seconds, total_miles, names, truck) -> Route:
    """Spread each step's time over its own points, so ETAs follow real road speeds."""
    raw = cumulative(points)
    if raw[-1] == 0:
        raise PlannerError("Origin and destination are the same place.")
    miles = [m * total_miles / raw[-1] for m in raw]
    seconds, elapsed = [0.0] * len(points), 0.0
    for (start, end), duration in zip(step_indexes, step_seconds, strict=True):
        span = miles[end] - miles[start]
        for i in range(start, end + 1):
            seconds[i] = elapsed + (duration * (miles[i] - miles[start]) / span if span else 0)
        elapsed += duration
        seconds[end] = elapsed
    return Route(points, miles, seconds, main_roads(names), truck)


def _parse_valhalla(trip: dict) -> Route:
    points, indexes, times, names = [], [], [], Counter()
    for leg in trip["legs"]:
        offset = len(points)
        points += decode_polyline(leg["shape"])
        if offset:
            indexes.append((offset - 1, offset))
            times.append(0.0)
        for step in leg["maneuvers"]:
            indexes.append((offset + step["begin_shape_index"], offset + step["end_shape_index"]))
            times.append(step["time"])
            for name in step.get("street_names", [])[:1]:
                names[road_name(name)] += step["length"]
    return _build(points, indexes, times, trip["summary"]["length"], names, True)


def _valhalla(stops: list[Point], load_lb: float, alternates: int = 0) -> list[Route]:
    locations = [{"lat": lat, "lon": lon} for lat, lon in stops]
    for via in locations[1:-1]:
        # "through" forbids turning back at the point; the filter keeps it on a main road.
        via.update(type="through", search_filter=MAIN_ROADS)
    data = request_json(
        "routing",
        "POST",
        VALHALLA_URL,
        ok=(200, 400),
        json={
            "locations": locations,
            "costing": "truck",
            "costing_options": {
                "truck": {"weight": round((EMPTY_TRUCK_LB + load_lb) / LB_PER_TONNE, 1)}
            },
            "alternates": alternates,
            "units": "miles",
        },
    )
    if "error" in data:
        if data.get("error_code") == 154:
            raise TripTooLong
        raise PlannerError("No truck route was found between these places.")
    return [_parse_valhalla(r["trip"]) for r in [data, *data.get("alternates", [])]]


def _parse_osrm(route: dict) -> Route:
    points, indexes, times, names = [], [], [], Counter()
    for leg in route["legs"]:
        for step in leg["steps"]:
            shape = [(lat, lon) for lon, lat in step["geometry"]["coordinates"]]
            start = max(len(points) - 1, 0)
            points += shape[1:] if points else shape
            indexes.append((start, len(points) - 1))
            times.append(step["duration"])
            if name := step.get("ref") or step.get("name"):
                names[road_name(name.split(";")[0])] += step["distance"]
    return _build(points, indexes, times, route["distance"] / 1609.344, names, False)


def _osrm(stops: list[Point], load_lb: float, alternates: int = 0) -> list[Route]:
    path = ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in stops)
    data = request_json(
        "routing",
        "GET",
        OSRM_URL + path,
        ok=(200, 400),
        params={
            "alternatives": alternates or "false",
            "overview": "false",
            "steps": "true",
            "geometries": "geojson",
            "continue_straight": "true",
        },
    )
    if data.get("code") != "Ok":
        raise PlannerError("No route was found between these places.")
    return [_parse_osrm(r) for r in data["routes"]]


def _cells(route: Route, size: float) -> set[tuple[int, int]]:
    return {(round(lat / size), round(lon / size)) for lat, lon in sample(route.points, size * 40)}


def overlap(a: Route, b: Route) -> float:
    """Share of the first route's path that the other one also uses.

    Short trips are compared on a finer grid, because their highways lie closer together.
    """
    size = min(0.05, 0.0003 * a.total_miles)  # degrees
    first, second = _cells(a, size), _cells(b, size)
    near = {(x + dx, y + dy) for x, y in second for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    return len(first & near) / len(first)


def doubles_back(route: Route) -> bool:
    """True if a detour drives out to its point and returns along the same road.

    Samples are 3 miles apart, so a repeated road always has one within 1.6 miles.
    """
    marks = sample(route.points, 3.0)
    repeats = sum(any(distance(p, q) < 1.6 for q in marks[i + 4 :]) for i, p in enumerate(marks))
    return repeats > 2


def _is_new(route: Route, found: list[Route]) -> bool:
    return all(overlap(route, other) <= MAX_OVERLAP for other in found)


def _join(first: Route, second: Route) -> Route:
    names = dict.fromkeys(
        road for pair in zip(first.roads, second.roads, strict=False) for road in pair
    )
    return Route(
        points=first.points + second.points[1:],
        miles=first.miles + [first.total_miles + m for m in second.miles[1:]],
        seconds=first.seconds + [first.total_seconds + s for s in second.seconds[1:]],
        roads=list(names)[:3],
        truck_profile=first.truck_profile and second.truck_profile,
    )


def _detour(engine, origin: Point, via: Point, destination: Point, load_lb: float) -> Route | None:
    try:
        try:
            return engine([origin, via, destination], load_lb)[0]
        except TripTooLong:
            halves = [engine(leg, load_lb)[0] for leg in ([origin, via], [via, destination])]
            return _join(*halves)
    except (PlannerError, TripTooLong) as exc:
        logger.info("Detour skipped: %s", exc or type(exc).__name__)
        return None


def _search(engine, origin: Point, destination: Point, load_lb: float) -> list[Route]:
    found: list[Route] = []
    for route in engine([origin, destination], load_lb, ROUTE_COUNT - 1):
        if _is_new(route, found):
            found.append(route)

    main = found[0]
    trip = distance(origin, destination)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for along, aside in DETOURS:
            if len(found) >= ROUTE_COUNT:
                break
            anchor = point_at(main.total_miles * along, main.points, main.miles)
            shifts = (trip * aside, -trip * aside)
            vias = [offset_point(origin, destination, anchor, shift) for shift in shifts]
            detours = pool.map(lambda v: _detour(engine, origin, v, destination, load_lb), vias)
            for route in sorted(filter(None, detours), key=lambda r: r.total_seconds):
                if (
                    route.total_seconds <= MAX_SLOWDOWN * main.total_seconds
                    and not doubles_back(route)
                    and _is_new(route, found)
                ):
                    found.append(route)
    return sorted(found[:ROUTE_COUNT], key=lambda r: r.total_seconds)


def find_routes(origin: Point, destination: Point, load_lb: float) -> list[Route]:
    key = f"routes:{origin[0]:.4f},{origin[1]:.4f}:{destination[0]:.4f},{destination[1]:.4f}"
    key += f":{round(load_lb)}"
    if (routes := cache.get(key)) is None:
        try:
            routes = _search(_valhalla, origin, destination, load_lb)
        except (TripTooLong, UpstreamError) as exc:
            logger.info("Falling back to OSRM: %s", type(exc).__name__)
            routes = _search(_osrm, origin, destination, load_lb)
        routes = [replace(r, outline=simplify(r.points, OUTLINE_TOLERANCE_MI)) for r in routes]
        complete = len(routes) == ROUTE_COUNT
        cache.set(key, routes, ROUTE_CACHE_SECONDS if complete else INCOMPLETE_CACHE_SECONDS)
    return routes
