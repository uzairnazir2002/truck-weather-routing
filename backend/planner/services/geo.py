"""Geometry helpers. Points are (lat, lon) in degrees and distances are in miles."""

from bisect import bisect_right
from math import asin, cos, hypot, radians, sin, sqrt

Point = tuple[float, float]
EARTH_RADIUS_MI = 3958.8
MILES_PER_DEGREE = 69.0


def distance(a: Point, b: Point) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MI * asin(min(1.0, sqrt(h)))


def cumulative(points: list[Point]) -> list[float]:
    total, out = 0.0, [0.0]
    for a, b in zip(points, points[1:], strict=False):
        total += distance(a, b)
        out.append(total)
    return out


def interpolate(x: float, xs: list[float], ys: list[float]) -> float:
    """Piecewise-linear lookup for non-decreasing xs, clamped at both ends."""
    if x <= xs[0]:
        return ys[0]
    if x >= xs[-1]:
        return ys[-1]
    i = bisect_right(xs, x)
    span = xs[i] - xs[i - 1]
    return ys[i - 1] + (ys[i] - ys[i - 1]) * ((x - xs[i - 1]) / span if span else 0)


def point_at(mile: float, points: list[Point], miles: list[float]) -> Point:
    i = min(max(bisect_right(miles, mile), 1), len(miles) - 1)
    a, b, span = points[i - 1], points[i], miles[i] - miles[i - 1]
    part = min(max((mile - miles[i - 1]) / span, 0.0), 1.0) if span else 0.0
    return a[0] + (b[0] - a[0]) * part, a[1] + (b[1] - a[1]) * part


def sample(points: list[Point], step: float) -> list[Point]:
    miles = cumulative(points)
    count = max(1, int(miles[-1] // step))
    return [point_at(miles[-1] * i / count, points, miles) for i in range(count + 1)]


def offset_point(a: Point, b: Point, middle: Point, miles: float) -> Point:
    """Move `middle` sideways from the a-b line. Positive is to the left of travel."""
    scale = cos(radians(middle[0]))
    dy, dx = b[0] - a[0], (b[1] - a[1]) * scale
    length = hypot(dx, dy) or 1.0
    shift = miles / MILES_PER_DEGREE
    return middle[0] + dx / length * shift, middle[1] - dy / length * shift / scale


def simplify(points: list[Point], tolerance_mi: float) -> list[int]:
    """Douglas-Peucker. Returns the kept indexes."""
    scale = cos(radians(points[len(points) // 2][0]))
    xy = [(p[1] * scale * MILES_PER_DEGREE, p[0] * MILES_PER_DEGREE) for p in points]
    keep, stack = {0, len(points) - 1}, [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        (x1, y1), (x2, y2) = xy[first], xy[last]
        dx, dy = x2 - x1, y2 - y1
        length_sq = dx * dx + dy * dy
        worst, index = tolerance_mi**2, None  # squared distances avoid a square root per point
        for i in range(first + 1, last):
            x, y = xy[i][0] - x1, xy[i][1] - y1
            t = (x * dx + y * dy) / length_sq if length_sq else 0.0
            if t >= 1.0:
                x, y = x - dx, y - dy
            elif t > 0.0:
                x, y = x - t * dx, y - t * dy
            d = x * x + y * y
            if d > worst:
                worst, index = d, i
        if index is not None:
            keep.add(index)
            stack += [(first, index), (index, last)]
    return sorted(keep)


def decode_polyline(encoded: str, precision: int = 6) -> list[Point]:
    values, current, shift, result = [], 0, 0, []
    for char in encoded:
        byte = ord(char) - 63
        current |= (byte & 0x1F) << shift
        shift += 5
        if byte < 0x20:
            values.append(~(current >> 1) if current & 1 else current >> 1)
            current = shift = 0
    lat = lon = 0
    factor = 10**precision
    for dlat, dlon in zip(values[::2], values[1::2], strict=True):
        lat, lon = lat + dlat, lon + dlon
        result.append((lat / factor, lon / factor))
    return result
