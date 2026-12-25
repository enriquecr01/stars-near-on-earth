"""HTTP access to Wikipedia that follows the Wikimedia robot policy.

https://wikitech.wikimedia.org/wiki/Robot_policy
https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy
"""
import logging
import threading
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests

logger = logging.getLogger(__name__)

USER_AGENT = (
    "StarsNearEarthBot/1.0 (https://stars-near-earth.enriquechavezr.com) "
    f"python-requests/{requests.__version__}"
)

MAX_PARALLEL_REQUESTS = 3
MIN_SECONDS_BETWEEN_REQUESTS = 0.25  # 4 requests per second
MAX_ATTEMPTS = 4
DEFAULT_RETRY_SECONDS = 5
REQUEST_TIMEOUT_SECONDS = 15


class WikipediaError(Exception):
    """A page could not be downloaded."""


class WikipediaClient:
    """Rate-limited client, shared by all threads of one scrape.

    When Wikipedia answers 429 or 503, every thread pauses, not only the one
    that got the response. The client stops sending requests at the deadline,
    so a limited scrape cannot run forever.
    """

    def __init__(self, max_seconds):
        self._session = requests.Session()
        self._session.headers["User-Agent"] = USER_AGENT
        self._lock = threading.Lock()
        self._next_request_at = 0.0
        self._deadline = time.monotonic() + max_seconds

    def get(self, url):
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._wait_for_turn(url)

            try:
                response = self._session.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
            except requests.RequestException as error:
                logger.warning("Wikipedia request failed: %s (%s)", url, error)
                raise WikipediaError(str(error)) from error

            if response.status_code == 200:
                return response

            logger.warning(
                "Wikipedia answered %s for %s (attempt %s, Retry-After: %s)",
                response.status_code,
                url,
                attempt,
                response.headers.get("Retry-After"),
            )

            if response.status_code not in (429, 503):
                break

            self._pause(retryAfterSeconds(response, attempt))

        raise WikipediaError(f"status {response.status_code} for {url}")

    def _wait_for_turn(self, url):
        while True:
            with self._lock:
                now = time.monotonic()
                start = max(now, self._next_request_at)
                if start >= self._deadline:
                    raise WikipediaError(f"no time left to request {url}")
                if start == now:
                    self._next_request_at = now + MIN_SECONDS_BETWEEN_REQUESTS
                    return
            # Check again after the sleep: another thread may have paused.
            time.sleep(start - now)

    def _pause(self, seconds):
        with self._lock:
            self._next_request_at = max(
                self._next_request_at, time.monotonic() + seconds
            )


def retryAfterSeconds(response, attempt):
    """Read Retry-After, which is a number of seconds or an HTTP date."""
    value = response.headers.get("Retry-After", "").strip()
    if value.isdigit():
        return max(int(value), 1)
    try:
        date = parsedate_to_datetime(value)
        return max((date - datetime.now(timezone.utc)).total_seconds(), 1)
    except (TypeError, ValueError):
        return DEFAULT_RETRY_SECONDS * attempt
