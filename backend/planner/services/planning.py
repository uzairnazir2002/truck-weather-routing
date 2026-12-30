"""Puts routes, forecasts and risk rules together and picks the best route."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from .geo import Point, interpolate, point_at
from .risk import Risk, assess
from .routing import Route, find_routes
from .weather import forecasts

HEATMAP_HOURS = 48


@dataclass(frozen=True)
class Trip:
    origin: Point
    destination: Point
    departure: datetime  # timezone-aware
    load_lb: float
    interval_mi: int


def checkpoint_miles(total: float, interval: float) -> list[float]:
    """Every `interval` miles from the start, plus the destination."""
    marks = [i * interval for i in range(int(total // interval) + 1)]
    if total - marks[-1] > 0.5 or len(marks) == 1:
        marks.append(total)
    else:
        marks[-1] = total
    return marks


def miles_covered(marks: list[float]) -> list[float]:
    """Each checkpoint stands for the road up to halfway to its neighbours."""
    edges = [marks[0], *((a + b) / 2 for a, b in zip(marks, marks[1:], strict=False)), marks[-1]]
    return [b - a for a, b in zip(edges, edges[1:], strict=False)]


def summarise(levels: list[Risk], covered: list[float]) -> dict:
    by_level = {risk.name.lower(): 0.0 for risk in Risk}
    for level, miles in zip(levels, covered, strict=True):
        by_level[level.name.lower()] += miles
    average = sum(lv * mi for lv, mi in zip(levels, covered, strict=True)) / sum(covered)
    return {
        "miles_by_risk": {name: round(miles, 1) for name, miles in by_level.items()},
        "average_risk": round(average, 2),
        "worst": int(max(levels)),
    }


def rank_key(route: dict) -> tuple:
    """The brief's order. No Travel miles come first: such a road is closed to this truck."""
    miles = route["miles_by_risk"]
    return (
        miles["no_travel"],
        miles["severe"],
        miles["high"],
        route["average_risk"],
        route["duration_s"],
    )


def _duration(seconds: float) -> str:
    minutes = round(seconds / 60)
    return f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"


def explain(ranked: list[dict]) -> str:
    """Says which rule decided the ranking between the best route and the runner-up."""
    best = ranked[0]
    if best["miles_by_risk"]["no_travel"] > 0:
        return (
            "Every route has a No Travel section for this load. Do not leave at this time: "
            "try another departure time or a lighter load."
        )
    if len(ranked) == 1:
        return "This is the only practical route between these places."
    other = ranked[1]
    decided = next(
        (i for i, (a, b) in enumerate(zip(rank_key(best), rank_key(other), strict=True)) if a != b),
        4,
    )
    if decided < 3:
        name = ("no_travel", "severe", "high")[decided]
        label = ("No Travel", "Severe", "High")[decided]
        mine, theirs = best["miles_by_risk"][name], other["miles_by_risk"][name]
        reason = f"This route has {mine:g} {label} miles, against {theirs:g} on the next best."
    elif decided == 3:
        reason = (
            f"The next best route has the same dangerous miles, but this one has a lower "
            f"average risk ({best['average_risk']:.2f} against {other['average_risk']:.2f})."
        )
    else:
        reason = (
            "This route and the next best have the same weather risk, "
            "so the faster of the two wins."
        )
    extra = best["duration_s"] - min(r["duration_s"] for r in ranked)
    if extra >= 60:
        reason += f" It takes {_duration(extra)} longer than the fastest route."
    return reason


def checkpoint_points(route: Route, interval_mi: float) -> list[Point]:
    marks = checkpoint_miles(route.total_miles, interval_mi)
    return [point_at(m, route.points, route.miles) for m in marks]


def _describe(route: Route, index: int, trip: Trip, end: datetime) -> dict:
    marks = checkpoint_miles(route.total_miles, trip.interval_mi)
    covered = miles_covered(marks)
    points = checkpoint_points(route, trip.interval_mi)
    start = trip.departure.timestamp()
    etas = [start + interpolate(m, route.miles, route.seconds) for m in marks]

    checkpoints, levels = [], []
    outlook = forecasts(points, trip.departure, end)
    for mark, point, eta, miles, forecast in zip(
        marks, points, etas, covered, outlook, strict=True
    ):
        now = forecast.at(eta)
        # Rated as displayed, so a wind shown as 35.0 mph is never listed as below 35.
        wind, rain, snow = round(now.wind, 1), round(now.rain, 3), round(now.snow, 2)
        level, cause = assess(wind, rain, snow, trip.load_lb)
        levels.append(level)
        checkpoints.append(
            {
                "mile": round(mark, 1),
                "miles_covered": round(miles, 1),
                "lat": round(point[0], 5),
                "lon": round(point[1], 5),
                "eta": datetime.fromtimestamp(eta, UTC).isoformat(timespec="seconds"),
                "timezone": forecast.timezone,
                "wind_mph": wind,
                "gust_mph": round(now.gust, 1),
                "rain_in_hr": rain,
                "snow_in_hr": snow,
                "risk": int(level),
                "cause": cause,
            }
        )

    kept = route.outline
    return {
        "id": index,
        "roads": route.roads,
        "distance_mi": round(route.total_miles, 1),
        "duration_s": round(route.total_seconds),
        "truck_profile": route.truck_profile,
        "path": [[round(route.points[i][1], 5), round(route.points[i][0], 5)] for i in kept],
        "path_miles": [round(route.miles[i], 2) for i in kept],
        "path_seconds": [round(route.seconds[i]) for i in kept],
        "checkpoints": checkpoints,
        **summarise(levels, covered),
    }


def forecast_end(trip: Trip, routes: list[Route]) -> datetime:
    """One shared window, so the map and the heatmap reuse the same cached forecasts."""
    slowest = timedelta(seconds=max(r.total_seconds for r in routes))
    return trip.departure + max(slowest, timedelta(hours=HEATMAP_HOURS)) + timedelta(hours=1)


def plan(trip: Trip) -> dict:
    routes = find_routes(trip.origin, trip.destination, trip.load_lb)
    end = forecast_end(trip, routes)
    # Load the weather for every route at once. _describe then reads it from the cache.
    everywhere = [p for route in routes for p in checkpoint_points(route, trip.interval_mi)]
    forecasts(everywhere, trip.departure, end)
    described = [_describe(route, i, trip, end) for i, route in enumerate(routes)]
    ranked = sorted(described, key=rank_key)
    return {
        "departure": trip.departure.isoformat(),
        "load_lb": trip.load_lb,
        "interval_mi": trip.interval_mi,
        "routes": ranked,
        "recommended_id": ranked[0]["id"],
        "travel_advised": ranked[0]["miles_by_risk"]["no_travel"] == 0,
        "reason": explain(ranked),
    }
