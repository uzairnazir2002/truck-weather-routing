import pytest

from planner.services.planning import checkpoint_miles, explain, miles_covered, rank_key, summarise
from planner.services.risk import Risk


def route(no_travel=0, severe=0, high=0, average=0.0, duration=3600, route_id=0):
    miles = {"low": 0, "moderate": 0, "high": high, "severe": severe, "no_travel": no_travel}
    return {
        "id": route_id,
        "miles_by_risk": miles,
        "average_risk": average,
        "duration_s": duration,
    }


def test_checkpoints_include_start_and_destination():
    assert checkpoint_miles(105, 25) == [0, 25, 50, 75, 100, 105]
    assert checkpoint_miles(100, 25) == [0, 25, 50, 75, 100]
    assert checkpoint_miles(8, 10) == [0, 8]


def test_no_double_checkpoint_right_before_the_destination():
    assert checkpoint_miles(100.3, 50) == [0, 50, 100.3]


def test_every_mile_belongs_to_exactly_one_checkpoint():
    covered = miles_covered([0, 25, 50, 60])
    assert covered == [12.5, 25, 17.5, 5]
    assert sum(covered) == 60


def test_summary_is_weighted_by_miles():
    result = summarise([Risk.LOW, Risk.SEVERE, Risk.LOW], [10, 20, 10])
    assert result["miles_by_risk"]["severe"] == 20
    assert result["average_risk"] == 1.5
    assert result["worst"] == Risk.SEVERE


@pytest.mark.parametrize(
    ("better", "worse"),
    [
        (route(severe=50), route(no_travel=1)),
        (route(severe=0, high=90, average=2), route(severe=1, high=0, average=0.1)),
        (route(high=5, average=1.5), route(high=6, average=0.2)),
        (route(average=0.2, duration=9000), route(average=0.3, duration=100)),
        (route(duration=100), route(duration=101)),
    ],
)
def test_ranking_follows_the_order_in_the_brief(better, worse):
    assert sorted([worse, better], key=rank_key)[0] is better


def test_explanation_names_the_deciding_rule_and_the_cost():
    text = explain([route(high=5, duration=7200), route(high=40, duration=3600)])
    assert "5 High miles, against 40" in text
    assert "1 h 0 min longer" in text


def test_explanation_only_compares_with_the_next_best_route():
    """A third route may be more dangerous, or faster, so the text must not speak for it."""
    safest = route(average=0.14, duration=7200)
    text = explain([safest, route(average=0.37, duration=7300), route(high=25, duration=3600)])
    assert "next best route has the same dangerous miles" in text
    assert "0.14 against 0.37" in text
    assert "1 h 0 min longer than the fastest route" in text


def test_equal_risk_still_mentions_a_faster_but_riskier_route():
    text = explain([route(duration=7200), route(duration=7300), route(average=0.1, duration=3600)])
    assert "faster of the two" in text
    assert "1 h 0 min longer than the fastest route" in text


def test_warns_when_no_route_is_safe():
    assert "Do not leave" in explain([route(no_travel=3), route(no_travel=9)])
