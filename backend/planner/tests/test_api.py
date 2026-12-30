from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.core.cache import cache
from django.test import Client

from planner.services import planning, routing, weather
from planner.services.errors import UpstreamError
from planner.services.weather import HOUR, Forecast

from .test_services import straight_route

CHICAGO = ZoneInfo("America/Chicago")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Two routes: a fast one through a storm at 40 degrees north and a calm one further north."""
    cache.clear()
    routes = [straight_route(40, 2.0), straight_route(41, 3.0)]

    def fake_forecasts(points, start, end):
        first = int(start.timestamp() // HOUR * HOUR)
        hours = int((end - start).total_seconds() // HOUR) + 3
        return [
            Forecast(
                "America/Chicago",
                first,
                wind=[50.0 if lat < 40.5 else 10.0] * hours,
                gust=[60.0] * hours,
                rain=[0.0] * hours,
                snow=[0.0] * hours,
            )
            for lat, _ in points
        ]

    monkeypatch.setattr(planning, "find_routes", lambda *a: routes)
    monkeypatch.setattr("planner.services.corridor.find_routes", lambda *a: routes)
    monkeypatch.setattr(planning, "forecasts", fake_forecasts)
    monkeypatch.setattr("planner.services.corridor.forecasts", fake_forecasts)
    monkeypatch.setattr("planner.serializers.timezone_at", lambda p: "America/Chicago")


def body(**changes):
    leave = datetime.now(CHICAGO) + timedelta(hours=3)
    return {
        "origin": {"lat": 40, "lon": -100},
        "destination": {"lat": 40, "lon": -98},
        "departure": leave.strftime("%Y-%m-%dT%H:%M"),
        "load_lb": 20_000,
        "interval_mi": 25,
        **changes,
    }


def post(path, data):
    return Client().post(path, data, content_type="application/json")


def test_recommends_the_calm_route_even_though_it_is_slower():
    data = post("/api/plan", body()).json()
    assert data["recommended_id"] == 1
    assert data["travel_advised"] is True
    assert data["routes"][1]["miles_by_risk"]["severe"] == pytest.approx(
        data["routes"][1]["distance_mi"], abs=0.5
    )


def test_heavier_load_turns_severe_into_no_travel():
    data = post("/api/plan", body(load_lb=35_000)).json()
    assert data["routes"][1]["miles_by_risk"]["no_travel"] > 0


def test_departure_is_read_as_local_time_at_the_origin():
    sent = body()
    data = post("/api/plan", sent).json()
    eta = datetime.fromisoformat(data["routes"][0]["checkpoints"][0]["eta"])
    assert eta.astimezone(CHICAGO).strftime("%Y-%m-%dT%H:%M") == sent["departure"]


def test_arrival_matches_the_route_duration():
    route = post("/api/plan", body()).json()["routes"][0]
    times = [datetime.fromisoformat(c["eta"]) for c in route["checkpoints"]]
    assert (times[-1] - times[0]).total_seconds() == pytest.approx(route["duration_s"], abs=2)


def test_corridor_has_49_hourly_frames():
    data = post("/api/corridor", body()).json()
    assert len(data["frames"]) == 49
    assert all(len(frame) == len(data["points"]) for frame in data["frames"])
    assert len(data["points"]) <= 150


@pytest.mark.parametrize(
    "changes",
    [
        {"load_lb": -1},
        {"load_lb": 99_000},
        {"interval_mi": 30},
        {"departure": "2020-01-01T08:00"},
        {"departure": "2099-01-01T08:00"},
        {"departure": "2027-13-45T08:00"},
        {"destination": {"lat": 40, "lon": -100.01}},
        {"origin": {"lat": 51.5, "lon": -0.1}},
    ],
)
def test_bad_input_is_rejected(changes):
    assert post("/api/plan", body(**changes)).status_code == 400


def test_upstream_failure_gives_a_clear_message(monkeypatch):
    def fail(*args):
        raise UpstreamError("The routing service did not respond. Please try again.")

    monkeypatch.setattr(planning, "find_routes", fail)
    response = post("/api/plan", body())
    assert response.status_code == 502
    assert "routing service" in response.json()["detail"]


def test_long_trips_fall_back_to_osrm(monkeypatch):
    def too_long(*args):
        raise routing.TripTooLong

    monkeypatch.setattr(routing, "_valhalla", too_long)
    monkeypatch.setattr(routing, "_osrm", lambda stops, *a: [straight_route(stops[1][0])])
    assert len(routing.find_routes((40, -100), (40, -98), 0)) == 3


def test_incomplete_results_are_kept_only_briefly(monkeypatch):
    kept = []
    monkeypatch.setattr(routing.cache, "set", lambda key, value, seconds: kept.append(seconds))
    for count in (3, 2):
        found = [straight_route(40 + i) for i in range(count)]
        monkeypatch.setattr(routing, "_search", lambda *args, found=found: found)
        routing.find_routes((40, -100), (40, -98), 0)
    assert kept == [routing.ROUTE_CACHE_SECONDS, routing.INCOMPLETE_CACHE_SECONDS]


def test_risk_always_matches_the_displayed_weather(monkeypatch):
    def almost_high(points, start, end):
        first = int(start.timestamp() // HOUR * HOUR)
        wind, calm = [34.96] * 60, [0.0] * 60
        return [Forecast("UTC", first, wind, wind, calm, calm) for _ in points]

    monkeypatch.setattr(planning, "forecasts", almost_high)
    checkpoint = post("/api/plan", body()).json()["routes"][0]["checkpoints"][0]
    assert (checkpoint["wind_mph"], checkpoint["risk"]) == (35.0, 2)


def test_nearby_points_share_one_forecast(monkeypatch):
    asked = []

    def fake_fetch(cells, first, last):
        asked.extend(cells)
        return [Forecast("UTC", 0, [1], [1], [0], [0]) for _ in cells]

    monkeypatch.setattr(weather, "_fetch", fake_fetch)
    now = datetime.now(CHICAGO)
    points = [(40.01, -100.01), (40.02, -100.02), (41, -100)]
    assert len(weather.forecasts(points, now, now)) == 3
    weather.forecasts(points, now, now)
    assert len(asked) == 2


def test_unknown_address_answers_in_json():
    response = Client().get("/api/nothing/")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not found."}
