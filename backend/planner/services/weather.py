"""Hourly forecasts from Open-Meteo, cached per location."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from django.core.cache import cache

from .errors import PlannerError
from .geo import Point
from .http import request_json

URL = "https://api.open-meteo.com/v1/forecast"
FIELDS = ("wind_speed_10m", "wind_gusts_10m", "rain", "showers", "snowfall")
CELL_DEGREES = 0.1  # about 7 miles, close to the resolution of the forecast models
# Reply times vary a lot, so many small requests side by side beat a few large ones.
BATCH_SIZE = 10
MAX_REQUESTS = 8
FORECAST_CACHE_SECONDS = 1800
HOUR = 3600


@dataclass(frozen=True)
class Conditions:
    wind: float  # sustained, mph
    gust: float  # mph
    rain: float  # inches per hour
    snow: float  # inches per hour


@dataclass(frozen=True)
class Forecast:
    timezone: str
    start: int  # unix time of the first hour
    wind: list[float]
    gust: list[float]
    rain: list[float]
    snow: list[float]

    def at(self, when: float) -> Conditions:
        """Wind is an instant value, so it is interpolated between hours. Rain and snow are
        totals for the hour that *ends* at each timestamp, so the hour containing `when` is
        used as it stands."""
        position = (when - self.start) / HOUR
        if not 0 <= position <= len(self.wind) - 1:
            raise PlannerError(
                "There is no forecast for part of this trip. Choose an earlier date."
            )
        before = int(position)
        after = min(before + 1, len(self.wind) - 1)
        part = position - before
        bucket = before if part == 0 else after
        return Conditions(
            wind=self.wind[before] + (self.wind[after] - self.wind[before]) * part,
            gust=self.gust[before] + (self.gust[after] - self.gust[before]) * part,
            rain=self.rain[bucket],
            snow=self.snow[bucket],
        )


def cell(point: Point) -> tuple[float, float]:
    return tuple(round(round(v / CELL_DEGREES) * CELL_DEGREES, 2) for v in point)


def _parse(item: dict) -> Forecast:
    hourly = item["hourly"]
    wind, gust, rain, showers, snow = (hourly[name] for name in FIELDS)
    # A gap in the data must never look like calm weather, so keep only complete hours.
    usable = 0
    for values in zip(wind, gust, rain, snow, strict=True):
        if None in values:
            break
        usable += 1
    if not usable:
        raise PlannerError("The weather service has no forecast for part of this trip.")
    return Forecast(
        timezone=item["timezone"],
        start=hourly["time"][0],
        wind=wind[:usable],
        gust=gust[:usable],
        rain=[r + (s or 0) for r, s in zip(rain, showers, strict=True) if r is not None][:usable],
        snow=snow[:usable],
    )


def _fetch(cells: list[tuple[float, float]], first: str, last: str) -> list[Forecast]:
    data = request_json(
        "weather",
        "GET",
        URL,
        params={
            "latitude": ",".join(str(c[0]) for c in cells),
            "longitude": ",".join(str(c[1]) for c in cells),
            "hourly": ",".join(FIELDS),
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timeformat": "unixtime",
            "timezone": "auto",
            "start_date": first,
            "end_date": last,
        },
    )
    return [_parse(item) for item in (data if isinstance(data, list) else [data])]


def _dates(start: datetime, end: datetime) -> tuple[str, str]:
    # A day either side covers the difference between UTC and local dates.
    first = (start.astimezone(UTC) - timedelta(days=1)).date().isoformat()
    last = (end.astimezone(UTC) + timedelta(days=1)).date().isoformat()
    return first, last


def _key(c: tuple[float, float], first: str, last: str) -> str:
    return f"wx:{c[0]}:{c[1]}:{first}:{last}"


def already_loaded(points: list[Point], start: datetime, end: datetime) -> dict[Point, Forecast]:
    """Forecasts that are in the cache, by location. Never makes a request."""
    keys = {_key(cell(p), *_dates(start, end)): cell(p) for p in points}
    return {keys[key]: forecast for key, forecast in cache.get_many(keys).items()}


def forecasts(points: list[Point], start: datetime, end: datetime) -> list[Forecast]:
    """Forecasts for each point covering start to end. Nearby points share one lookup."""
    first, last = _dates(start, end)
    wanted = [cell(p) for p in points]
    keys = {c: _key(c, first, last) for c in wanted}
    cached = cache.get_many(keys.values())
    missing = [c for c, key in keys.items() if key not in cached]
    batches = [missing[i : i + BATCH_SIZE] for i in range(0, len(missing), BATCH_SIZE)]
    if batches:
        with ThreadPoolExecutor(max_workers=MAX_REQUESTS) as pool:
            for batch, results in zip(
                batches, pool.map(lambda b: _fetch(b, first, last), batches), strict=True
            ):
                fresh = {keys[c]: f for c, f in zip(batch, results, strict=True)}
                cache.set_many(fresh, FORECAST_CACHE_SECONDS)
                cached.update(fresh)
    return [cached[keys[c]] for c in wanted]


def timezone_at(point: Point) -> str:
    key = "tz:{}:{}".format(*cell(point))
    if (name := cache.get(key)) is None:
        lat, lon = cell(point)
        params = {"latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 1}
        name = request_json("weather", "GET", URL, params=params)["timezone"]
        cache.set(key, name, 7 * 24 * HOUR)
    return name
