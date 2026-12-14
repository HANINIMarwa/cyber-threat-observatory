"""
scrapers/otx.py
---------------
AlienVault OTX — subscribed threat-intelligence "pulses" (curated indicator sets
with names, tags and descriptions).

Requires a free API key: create an account at https://otx.alienvault.com/, then
copy your key from the settings page into OTX_API_KEY (see config). Subscribe to a
few pulses/authors so /pulses/subscribed returns data.

API: GET https://otx.alienvault.com/api/v1/pulses/subscribed
Docs: https://otx.alienvault.com/api
"""

from __future__ import annotations

import logging
from datetime import datetime, date

from scrapers.base import BaseScraper
from models import Incident
from taxonomy import classify_vector, category_for, Sector, RiskOrigin
import config

log = logging.getLogger("observatoire.scraper.otx")

ENDPOINT = "https://otx.alienvault.com/api/v1/pulses/subscribed"


class OTXScraper(BaseScraper):
    source_name = "otx"

    def fetch(self, limit: int = 100) -> list[Incident]:
        if not config.OTX_API_KEY:
            log.warning("No OTX_API_KEY set — skipping OTX.")
            return []

        headers = {"X-OTX-API-KEY": config.OTX_API_KEY}
        params = {"limit": min(limit, 50)}
        resp = self._request("GET", ENDPOINT, headers=headers, params=params)
        payload = resp.json()

        incidents: list[Incident] = []
        for pulse in payload.get("results", [])[:limit]:
            tags = pulse.get("tags") or []
            name = pulse.get("name", "")
            desc = pulse.get("description", "")
            vector = classify_vector(name, desc, " ".join(tags))
            targeted_countries = pulse.get("targeted_countries") or []
            region = "Morocco" if "Morocco" in targeted_countries else None
            incidents.append(
                Incident(
                    source=self.source_name,
                    date_observed=_parse_date(pulse.get("created")),
                    threat_category=category_for(vector),
                    threat_vector=vector,
                    description=f"{name} [{', '.join(tags)}]".strip(),
                    severity=2,
                    sector=Sector.UNKNOWN,
                    region=region,
                    risk_origin=RiskOrigin.EXTERNE,
                    indicator=pulse.get("id"),
                    raw_payload={k: pulse.get(k) for k in
                                 ("id", "name", "tags", "created",
                                  "targeted_countries", "malware_families")},
                )
            )
        log.info("OTX: %d incidents", len(incidents))
        return incidents


def _parse_date(value: str | None) -> date:
    if not value:
        return date.today()
    try:
        return datetime.fromisoformat(value.replace("Z", "")).date()
    except ValueError:
        return date.today()
