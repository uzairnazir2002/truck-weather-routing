from types import SimpleNamespace

import pytest

from planner.services import http
from planner.services.errors import UpstreamError


@pytest.fixture
def replies(monkeypatch):
    """Queue status codes to return, and record how long the app waited between tries."""
    queue, waited = [], []

    def request(*args, **kwargs):
        return SimpleNamespace(status_code=queue.pop(0), json=lambda: {"ok": True})

    monkeypatch.setattr(http.session, "request", request)
    monkeypatch.setattr(http.time, "sleep", waited.append)
    return queue, waited


def test_waits_longer_when_the_service_is_busy(replies):
    queue, waited = replies
    queue += [429] * 5 + [200]
    assert http.request_json("weather", "GET", "https://example.test") == {"ok": True}
    assert waited == [2, 8, 15, 20, 15]
    assert sum(waited) >= 60  # the services count requests per minute


@pytest.mark.parametrize(
    ("codes", "message"),
    [([429] * 6, "busy"), ([503] * 2, "returned an error"), ([400], "returned an error")],
)
def test_gives_up_with_a_readable_message(replies, codes, message):
    queue, _ = replies
    queue += codes
    with pytest.raises(UpstreamError, match=message):
        http.request_json("weather", "GET", "https://example.test")
    assert not queue
