"""
scrapers/base.py
----------------
Shared plumbing for every feed scraper: a requests session with retries, simple
rate limiting, and a uniform interface. Each concrete scraper implements fetch()
and returns a list[Incident].
"""

from __future__ import annotations

import time
import logging
from abc import ABC, abstractmethod

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from models import Incident

log = logging.getLogger("observatoire.scraper")


class BaseScraper(ABC):
    #: human-readable source id, also written into Incident.source
    source_name: str = "base"

    def __init__(self, min_interval: float = 1.0, timeout: int = 30):
        self.min_interval = min_interval          # seconds between requests (rate limit)
        self.timeout = timeout
        self._last_request = 0.0
        self.session = self._build_session()

    @staticmethod
    def _build_session() -> requests.Session:
        session = requests.Session()
        retries = Retry(
            total=4,
            backoff_factor=1.5,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET", "POST"),
        )
        adapter = HTTPAdapter(max_retries=retries)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        session.headers.update({"User-Agent": "CMRPI-Observatoire/1.0 (PFA 2026)"})
        return session

    def _respect_rate_limit(self) -> None:
        elapsed = time.time() - self._last_request
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_request = time.time()

    def _request(self, method: str, url: str, **kwargs) -> requests.Response:
        self._respect_rate_limit()
        log.debug("%s %s", method, url)
        resp = self.session.request(method, url, timeout=self.timeout, **kwargs)
        if resp.status_code >= 400:
            # Log the response body — abuse.ch/OTX error bodies usually say exactly
            # what's wrong (bad key, wrong method, etc.), which a bare status code hides.
            log.error("HTTP %s from %s — body: %s", resp.status_code, url, resp.text[:500])
        resp.raise_for_status()
        return resp

    @abstractmethod
    def fetch(self, limit: int = 100) -> list[Incident]:
        """Pull recent records from the source and return normalised Incidents."""
        raise NotImplementedError
