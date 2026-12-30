from collections import Counter

import pytest

from planner.services import routing
from planner.services.corridor import _latitude, _mercator_y, nearest_known
from planner.services.errors import PlannerError
from planner.services.geo import cumulative, decode_polyline, distance, point_at, simplify
from planner.services.weather import Forecast, _parse


def straight_route(lat, hours=2.0, lon_from=-100.0, lon_to=-98.0):
    points = [(lat, lon_from + (lon_to - lon_from) * i / 50) for i in range(51)]
    miles = cumulative(points)
    seconds = [hours * 3600 * m / miles[-1] for m in miles]
    return routing.Route(points, miles, seconds, ["I-80"], True, [0, 50])


def test_distance_chicago_to_denver():
    assert distance((41.88, -87.63), (39.74, -104.99)) == pytest.approx(918, abs=5)


def test_polyline_decoding():
    # The example from Google's description of the format, which uses five decimals.
    assert decode_polyline("_p~iF~ps|U_ulLnnqC_mqNvxq`@", precision=5) == [
        (38.5, -120.2),
        (40.7, -120.95),
        (43.252, -126.453),
    ]


def test_simplify_keeps_corners():
    points = [(40, -100), (40, -99.5), (40, -99), (40.5, -99), (41, -99)]
    assert simplify(points, 0.05)[0] == 0
    assert 2 in simplify(points, 0.05)
    assert 1 not in simplify(points, 0.05)


def test_point_at_stops_at_both_ends():
    points, miles = [(40, -100), (40, -99), (41, -99)], [0, 50, 100]
    assert point_at(25, points, miles) == (40, -99.5)
    assert point_at(-1, points, miles) == (40, -100)
    assert point_at(999, points, miles) == (41, -99)


def test_mercator_round_trip():
    assert _latitude(_mercator_y(41.88)) == pytest.approx(41.88)


def test_wind_is_interpolated_and_rain_uses_the_hour_it_fell_in():
    forecast = Forecast(
        "UTC", 0, wind=[10, 20, 30], gust=[10, 20, 30], rain=[1, 2, 3], snow=[0] * 3
    )
    now = forecast.at(1800)
    assert now.wind == 15
    assert now.rain == 2  # total for the hour ending at 01:00
    assert forecast.at(3600).rain == 2


def test_no_forecast_is_an_error_not_calm_weather():
    forecast = Forecast("UTC", 0, wind=[1, 1], gust=[1, 1], rain=[0, 0], snow=[0, 0])
    with pytest.raises(PlannerError):
        forecast.at(3 * 3600)


def test_showers_count_as_rain_and_gaps_end_the_forecast():
    forecast = _parse(
        {
            "timezone": "America/Chicago",
            "hourly": {
                "time": [0, 3600, 7200],
                "wind_speed_10m": [5, 6, None],
                "wind_gusts_10m": [8, 9, 9],
                "rain": [0.1, 0.0, 0.0],
                "showers": [0.2, 0.1, 0.0],
                "snowfall": [0, 0, 0],
            },
        }
    )
    assert forecast.rain == pytest.approx([0.3, 0.1])
    assert len(forecast.wind) == 2


def test_step_times_are_kept_when_building_a_route():
    points = [(40, -100), (40, -99), (40, -98)]
    built = routing._build(points, [(0, 1), (1, 2)], [3600, 7200], 110, Counter({"I-80": 1}), True)
    assert built.seconds == pytest.approx([0, 3600, 10800])
    assert built.total_miles == pytest.approx(110)


def test_overlap_tells_routes_apart():
    assert routing.overlap(straight_route(40), straight_route(40)) == 1
    assert routing.overlap(straight_route(40), straight_route(41)) == 0


def test_highways_a_few_miles_apart_differ_only_on_short_trips():
    def pair(lon_to):
        return [straight_route(lat, lon_from=-97.5, lon_to=lon_to) for lat in (32.75, 32.81)]

    assert routing.overlap(*pair(-97.0)) == 0
    assert routing.overlap(*pair(-92.0)) == 1


def test_out_and_back_detours_are_rejected():
    out = [(40, -100 + i / 25) for i in range(51)]
    points = out + out[-2:20:-1]
    miles = cumulative(points)
    assert routing.doubles_back(routing.Route(points, miles, miles, [], True))
    assert not routing.doubles_back(straight_route(40))


def test_detours_fill_the_list_up_to_three_routes():
    calls = []

    def engine(stops, load_lb, alternates=0):
        calls.append(stops)
        if len(stops) == 2:
            return [straight_route(40), straight_route(40, hours=2.1)]  # a duplicate
        return [straight_route(stops[1][0], hours=2.5)]

    found = routing._search(engine, (40, -100), (40, -98), 0)
    assert len(found) == 3
    assert [r.total_seconds for r in found] == sorted(r.total_seconds for r in found)


def test_search_moves_along_the_route_when_its_middle_has_no_alternative():
    def engine(stops, load_lb, alternates=0):
        if len(stops) == 2:
            return [straight_route(40)]
        lat, lon = stops[1]
        return [straight_route(lat if lon > -98.8 else 40)]

    assert len(routing._search(engine, (40, -100), (40, -98), 0)) == 3


def test_very_slow_detours_are_not_offered():
    def engine(stops, load_lb, alternates=0):
        return [straight_route(stops[1][0], hours=2 if len(stops) == 2 else 9)]

    assert len(routing._search(engine, (40, -100), (40, -98), 0)) == 1


def test_detours_over_the_distance_limit_are_joined_from_two_halves():
    def engine(stops, load_lb, alternates=0):
        if len(stops) == 3:
            raise routing.TripTooLong
        return [straight_route(40, hours=1, lon_from=stops[0][1], lon_to=stops[1][1])]

    joined = routing._detour(engine, (40, -100), (40, -99), (40, -98), 0)
    assert joined.total_seconds == pytest.approx(7200)
    assert joined.total_miles == pytest.approx(distance((40, -100), (40, -98)), rel=0.01)
    assert joined.miles == sorted(joined.miles)


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("I 45 South", "I-45"),
        ("South Interstate 45", "I-45"),
        ("US 20", "US-20"),
        ("West Commerce Street", "Commerce Street"),
        ("New York State Thruway", "New York State Thruway"),
        ("I 45 Frontage Road", "I-45"),
        ("I 5 Truck", "I-5"),
        ("US 30 Truck", "US-30 Truck"),
    ],
)
def test_road_names_are_written_one_way(raw, clean):
    assert routing.road_name(raw) == clean


def test_route_is_named_after_highways_not_city_streets():
    names = Counter({"I-80": 700, "1st Street": 9, "US-50": 5})
    assert routing.main_roads(names) == ["I-80", "US-50"]
    assert routing.main_roads(Counter({"Main Street": 5, "Oak Street": 1})) == ["Main Street"]


def test_heatmap_reuses_only_the_closest_nearby_forecast():
    cells, step = [(0, 0), (1, 0), (5, 5)], 0.5
    known = {(0.0, 0.1): "near", (0.0, 0.2): "further", (0.0, 5.0): "outside the map"}
    assert nearest_known(cells, step, known) == {(0, 0): "near"}
