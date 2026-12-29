"""Weather risk rules from the brief. Pure functions with no I/O."""

from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


# Lower limits of Moderate, High, Severe and No Travel.
WIND_MPH = (25.0, 35.0, 45.0, 55.0)
RAIN_IN_HR = (0.10, 0.25, 0.50, 1.00)
SNOW_IN_HR = (0.5, 1.0, 2.0, 3.0)

NO_TRAVEL_LOAD_LB = 30_000  # with wind of 45 mph or more
SEVERE_LOAD_LB = 40_000  # with wind of 35 mph or more


def _band(value: float, limits: tuple[float, ...], top_inclusive: bool) -> Risk:
    """Rain and snow become No Travel only *above* the last limit; wind does so *at* it."""
    level = sum(value >= limit for limit in limits)
    if level == Risk.NO_TRAVEL and value == limits[-1] and not top_inclusive:
        level = Risk.SEVERE
    return Risk(level)


def wind_risk(mph: float, load_lb: float) -> Risk:
    level = _band(mph, WIND_MPH, top_inclusive=True)
    if level == Risk.SEVERE and load_lb > NO_TRAVEL_LOAD_LB:
        return Risk.NO_TRAVEL
    if level == Risk.HIGH and load_lb > SEVERE_LOAD_LB:
        return Risk.SEVERE
    return level


def rain_risk(inches_per_hour: float) -> Risk:
    return _band(inches_per_hour, RAIN_IN_HR, top_inclusive=False)


def snow_risk(inches_per_hour: float) -> Risk:
    return _band(inches_per_hour, SNOW_IN_HR, top_inclusive=False)


def assess(wind: float, rain: float, snow: float, load_lb: float) -> tuple[Risk, str | None]:
    """Overall risk is the worst single condition. Also returns which one caused it."""
    levels = {
        "wind": wind_risk(wind, load_lb),
        "rain": rain_risk(rain),
        "snow": snow_risk(snow),
    }
    cause = max(levels, key=levels.get)
    return levels[cause], (cause if levels[cause] > Risk.LOW else None)


def _score(value: float, limits: tuple[float, ...], level: Risk) -> float:
    edges = (0.0, *limits)
    band = min(sum(value >= limit for limit in limits), 3)
    fraction = (value - edges[band]) / (edges[band + 1] - edges[band])
    return level + min(max(fraction, 0.0), 0.99)


def heat_score(wind: float, rain: float, snow: float, load_lb: float) -> float:
    """Continuous 0-4.99 value for the heatmap. Its whole part is always the risk level."""
    return max(
        _score(wind, WIND_MPH, wind_risk(wind, load_lb)),
        _score(rain, RAIN_IN_HR, rain_risk(rain)),
        _score(snow, SNOW_IN_HR, snow_risk(snow)),
    )
