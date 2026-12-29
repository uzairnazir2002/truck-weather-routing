"""Forecast grid around the routes, used for the 0-48 hour heatmap."""

from math import asinh, atan, cos, degrees, pi, radians, sinh, tan

from .geo import MILES_PER_DEGREE, sample
from .planning import HEATMAP_HOURS, Trip, forecast_end
from .risk import heat_score
from .routing import find_routes
from .weather import HOUR, forecasts

MAX_CELLS = 150
MIN_STEP_MI = 8.0
REACH = 1.6  # how far the corridor extends either side of a route, in grid steps


def _mercator_y(lat: float) -> float:
    return degrees(asinh(tan(radians(lat))))


def _latitude(y: float) -> float:
    return degrees(atan(sinh(y * pi / 180)))


def grid_cells(paths: list[list[tuple[float, float]]], step_mi: float) -> tuple[float, set]:
    """Cells of a Web Mercator grid that lie within reach of any route."""
    middle = paths[0][len(paths[0]) // 2][0]
    step = step_mi / MILES_PER_DEGREE / cos(radians(middle))
    reach = int(REACH) + 1
    cells = set()
    for path in paths:
        for lat, lon in path:
            x, y = lon / step, _mercator_y(lat) / step
            for i in range(round(x) - reach, round(x) + reach + 1):
                for j in range(round(y) - reach, round(y) + reach + 1):
                    if (i - x) ** 2 + (j - y) ** 2 <= REACH**2:
                        cells.add((i, j))
    return step, cells


def corridor(trip: Trip) -> dict:
    routes = find_routes(trip.origin, trip.destination, trip.load_lb)
    paths = [sample(r.points, 4.0) for r in routes]
    step_mi = MIN_STEP_MI
    step, cells = grid_cells(paths, step_mi)
    while len(cells) > MAX_CELLS:
        step_mi *= 1.15
        step, cells = grid_cells(paths, step_mi)

    ordered = sorted(cells)
    points = [(_latitude(j * step), i * step) for i, j in ordered]
    outlook = forecasts(points, trip.departure, forecast_end(trip, routes))
    start = trip.departure.timestamp()

    frames = []
    for hour in range(HEATMAP_HOURS + 1):
        now = [f.at(start + hour * HOUR) for f in outlook]
        frames.append([round(heat_score(c.wind, c.rain, c.snow, trip.load_lb), 2) for c in now])
    return {
        "departure": trip.departure.isoformat(),
        "step": step,  # grid spacing in Web Mercator degrees
        "points": [[round(i * step, 5), round(j * step, 5)] for i, j in ordered],
        "frames": frames,  # frames[hour][point] = 0-4.99, whole part is the risk level
    }
