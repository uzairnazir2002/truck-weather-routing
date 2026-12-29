import pytest

from planner.services.risk import Risk, assess, heat_score, rain_risk, snow_risk, wind_risk

LIGHT = 10_000


@pytest.mark.parametrize(
    ("mph", "expected"),
    [
        (0, Risk.LOW), (24.9, Risk.LOW), (25, Risk.MODERATE), (34.9, Risk.MODERATE),
        (35, Risk.HIGH), (44.9, Risk.HIGH), (45, Risk.SEVERE), (54.9, Risk.SEVERE),
        (55, Risk.NO_TRAVEL), (90, Risk.NO_TRAVEL),
    ],
)  # fmt: skip
def test_wind_bands(mph, expected):
    assert wind_risk(mph, LIGHT) == expected


@pytest.mark.parametrize(
    ("rate", "expected"),
    [
        (0, Risk.LOW), (0.09, Risk.LOW), (0.10, Risk.MODERATE), (0.25, Risk.HIGH),
        (0.50, Risk.SEVERE), (1.00, Risk.SEVERE), (1.01, Risk.NO_TRAVEL),
    ],
)  # fmt: skip
def test_rain_bands(rate, expected):
    assert rain_risk(rate) == expected


@pytest.mark.parametrize(
    ("rate", "expected"),
    [
        (0.49, Risk.LOW), (0.5, Risk.MODERATE), (1.0, Risk.HIGH), (2.0, Risk.SEVERE),
        (3.0, Risk.SEVERE), (3.01, Risk.NO_TRAVEL),
    ],
)  # fmt: skip
def test_snow_bands(rate, expected):
    assert snow_risk(rate) == expected


@pytest.mark.parametrize(
    ("mph", "load", "expected"),
    [
        (50, 30_000, Risk.SEVERE),  # the limit is "more than" 30,000 lb
        (50, 30_001, Risk.NO_TRAVEL),
        (40, 40_000, Risk.HIGH),
        (40, 40_001, Risk.SEVERE),
        (34.9, 48_000, Risk.MODERATE),
        (55, 0, Risk.NO_TRAVEL),
    ],
)
def test_load_rules(mph, load, expected):
    assert wind_risk(mph, load) == expected


def test_worst_condition_wins_and_is_named():
    assert assess(wind=26, rain=0.6, snow=0, load_lb=LIGHT) == (Risk.SEVERE, "rain")
    assert assess(wind=5, rain=0, snow=0, load_lb=LIGHT) == (Risk.LOW, None)


def test_heat_score_always_agrees_with_the_risk_level():
    for load in (0, 30_001, 40_001):
        for wind in range(0, 80):
            for rain in (0, 0.1, 0.3, 1.0, 1.5):
                for snow in (0, 0.5, 3.0, 3.5):
                    level, _ = assess(wind, rain, snow, load)
                    assert int(heat_score(wind, rain, snow, load)) == level
