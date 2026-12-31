"""One small wrapper for outgoing requests: timeouts, retries and readable errors."""

import logging
import time

import requests

from .errors import UpstreamError

logger = logging.getLogger(__name__)
HEADERS = {"User-Agent": "truck-weather-routing/1.0"}
# Reusing connections avoids a slow secure handshake for every lookup.
session = requests.Session()
session.headers.update(HEADERS)
RETRY_STATUSES = {429, 500, 502, 503, 504}
RETRY_WAITS = (1.2,)
# Free services limit requests per minute, so "busy" is worth waiting a whole minute.
BUSY_WAITS = (2, 8, 15, 20, 15)


def request_json(service: str, method: str, url: str, *, ok=(200,), timeout=25, **kwargs):
    """Return parsed JSON for any status in `ok`, otherwise raise UpstreamError."""
    attempt = 0
    while True:
        waits = RETRY_WAITS
        try:
            response = session.request(method, url, timeout=timeout, **kwargs)
        except requests.RequestException as exc:
            logger.warning("%s request failed: %s", service, type(exc).__name__)
            error = f"The {service} service did not respond. Please try again."
        else:
            if response.status_code in ok:
                try:
                    return response.json()
                except ValueError:
                    raise UpstreamError(
                        f"The {service} service sent an unreadable reply."
                    ) from None
            logger.warning("%s returned HTTP %s", service, response.status_code)
            if response.status_code == 429:
                waits = BUSY_WAITS
                error = f"The free {service} service is busy. Please wait a minute and try again."
            else:
                error = f"The {service} service returned an error. Please try again."
            if response.status_code not in RETRY_STATUSES:
                raise UpstreamError(error)
        if attempt >= len(waits):
            raise UpstreamError(error)
        time.sleep(waits[attempt])
        attempt += 1
