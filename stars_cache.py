"""Keeps the last scraped stars in memory, because a scrape takes a while."""
import logging
import threading
import time

logger = logging.getLogger(__name__)

FRESH_SECONDS = 24 * 60 * 60
# Used when some pages failed, or when the whole scrape failed.
RETRY_SECONDS = 30 * 60
# Without any saved stars, wait this long after a failure to scrape again.
FIRST_SCRAPE_RETRY_SECONDS = 60


class ScrapeUnavailable(Exception):
    """The last scrape failed a moment ago and there are no saved stars."""


class StarsCache:
    """Runs one scrape at a time.

    The first request waits for the scrape. Later requests get the saved
    result at once, and an expired result is refreshed in the background.

    `scrape` returns (data, complete).
    """

    def __init__(self, scrape):
        self._scrape = scrape
        self._scrape_lock = threading.Lock()
        self._data = None
        self._expires_at = 0.0
        self._blocked_until = 0.0

    def get(self):
        if self._data is None:
            with self._scrape_lock:
                # Another request may have finished the scrape meanwhile.
                if self._data is None:
                    self._first_scrape()
        elif time.monotonic() >= self._expires_at:
            if self._scrape_lock.acquire(blocking=False):
                threading.Thread(target=self._refresh_in_background, daemon=True).start()
        return self._data

    def _first_scrape(self):
        if time.monotonic() < self._blocked_until:
            raise ScrapeUnavailable("the last scrape failed, try again later")
        try:
            self._refresh()
        except Exception:
            self._blocked_until = time.monotonic() + FIRST_SCRAPE_RETRY_SECONDS
            raise

    def _refresh(self):
        data, complete = self._scrape()
        self._expires_at = time.monotonic() + (
            FRESH_SECONDS if complete else RETRY_SECONDS
        )
        self._data = data

    def _refresh_in_background(self):
        try:
            self._refresh()
        except Exception:
            logger.exception("Refresh failed, keeping the previous stars")
            self._expires_at = time.monotonic() + RETRY_SECONDS
        finally:
            self._scrape_lock.release()
