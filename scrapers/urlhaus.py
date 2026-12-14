"""
scrapers/urlhaus.py
-------------------
Abuse.ch URLhaus — recent malicious URLs (malware distribution, phishing hosts).

IMPLEMENTATION NOTE: during the internship (July 2026) we used the plain CSV
export (downloads/csv_recent/) because it needed no key. abuse.ch retired those
keyless exports on 21 October 2026 (HTTP 410), so the scraper now uses the JSON
API with the same abuse.ch Auth-Key as MalwareBazaar.

API: GET https://urlhaus-api.abuse.ch/v1/urls/recent/limit/<n>/  (header Auth-Key)
Docs: https://urlhaus.abuse.ch/api/
"""

from __future__ import annotations

import logging
from datetime import datetime, date

from scrapers.base import BaseScraper
from models import Incident
from taxonomy import classify_vector, category_for, Sector, RiskOrigin
import config

log = logging.getLogger("observatoire.scraper.urlhaus")

ENDPOINT = "https://urlhaus-api.abuse.ch/v1/urls/recent/limit/{limit}/"


class URLhausScraper(BaseScraper):
    source_name = "urlhaus"

    def fetch(self, limit: int = 100) -> list[Incident]:
        if not config.ABUSE_CH_AUTH_KEY:
            log.warning("No ABUSE_CH_AUTH_KEY set — skipping URLhaus.")
            return []

        limit = max(1, min(limit, 1000))          # API maximum is 1000
        resp = self._request("GET", ENDPOINT.format(limit=limit),
                             headers={"Auth-Key": config.ABUSE_CH_AUTH_KEY})
        payload = resp.json()
        if payload.get("query_status") != "ok":
            log.error("URLhaus returned status: %s", payload.get("query_status"))
            return []

        incidents = [to_incident(entry) for entry in payload.get("urls", [])[:limit]]
        log.info("URLhaus: %d incidents", len(incidents))
        return incidents


def to_incident(entry: dict) -> Incident:
    """Normalise one URLhaus API record into the unified Incident schema."""
    tags = entry.get("tags") or []
    threat = entry.get("threat") or ""
    vector = classify_vector(threat, " ".join(tags))
    url_status = entry.get("url_status", "")
    return Incident(
        source="urlhaus",
        date_observed=_parse_date(entry.get("date_added")),
        threat_category=category_for(vector),
        threat_vector=vector,
        description=f"{threat} [{', '.join(tags)}] status={url_status}".strip(),
        severity=3 if url_status == "online" else 2,
        sector=Sector.UNKNOWN,
        region=None,
        risk_origin=RiskOrigin.EXTERNE,
        indicator=entry.get("url"),
        raw_payload=entry,
    )


def _parse_date(value: str | None) -> date:
    if not value:
        return date.today()
    # URLhaus API format: "2026-12-14 20:47:05 UTC"
    try:
        return datetime.strptime(value.replace(" UTC", ""), "%Y-%m-%d %H:%M:%S").date()
    except ValueError:
        return date.today()
