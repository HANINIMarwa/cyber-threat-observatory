"""
scrapers/nvd.py
---------------
NIST NVD — recently published CVEs, with CVSS -> 0-4 severity mapping.

An API key is optional but strongly recommended (raises the rate limit from
5 to 50 requests / 30s). Request one free at https://nvd.nist.gov/developers/request-an-api-key
and set NVD_API_KEY (see config).

API: GET https://services.nvd.nist.gov/rest/json/cves/2.0
Docs: https://nvd.nist.gov/developers/vulnerabilities
"""

from __future__ import annotations

import logging
from datetime import datetime, date, timedelta

from scrapers.base import BaseScraper
from models import Incident
from taxonomy import ThreatVector, ThreatCategory, Sector, RiskOrigin
import config

log = logging.getLogger("observatoire.scraper.nvd")

ENDPOINT = "https://services.nvd.nist.gov/rest/json/cves/2.0"


def cvss_to_severity(score: float) -> int:
    """Map a CVSS base score (0-10) onto the guide's 0-4 severity scale."""
    if score >= 9.0:
        return 4
    if score >= 7.0:
        return 3
    if score >= 4.0:
        return 2
    if score > 0.0:
        return 1
    return 0


class NVDScraper(BaseScraper):
    source_name = "cve_nvd"

    def __init__(self, days_back: int = 7, **kwargs):
        # NVD allows 5 req/30s without a key -> ~6s spacing is safe
        super().__init__(min_interval=0.7 if config.NVD_API_KEY else 6.0, **kwargs)
        self.days_back = days_back

    def fetch(self, limit: int = 100) -> list[Incident]:
        headers = {}
        if config.NVD_API_KEY:
            headers["apiKey"] = config.NVD_API_KEY

        end = datetime.utcnow()
        start = end - timedelta(days=self.days_back)
        params = {
            "pubStartDate": start.strftime("%Y-%m-%dT00:00:00.000"),
            "pubEndDate": end.strftime("%Y-%m-%dT23:59:59.000"),
            "resultsPerPage": min(limit, 2000),
        }

        resp = self._request("GET", ENDPOINT, headers=headers, params=params)
        payload = resp.json()

        incidents: list[Incident] = []
        for item in payload.get("vulnerabilities", [])[:limit]:
            cve = item.get("cve", {})
            cve_id = cve.get("id", "")
            description = _english_description(cve)
            score, _sev_label = _best_cvss(cve)
            incidents.append(
                Incident(
                    source=self.source_name,
                    date_observed=_parse_date(cve.get("published")),
                    threat_category=ThreatCategory.STRATEGIQUE,   # unpatched flaws = strategic exposure
                    threat_vector=ThreatVector.VULNERABILITY,
                    description=f"{cve_id}: {description[:200]}",
                    severity=cvss_to_severity(score),
                    sector=Sector.UNKNOWN,
                    risk_origin=RiskOrigin.EXTERNE,
                    indicator=cve_id,
                    raw_payload=cve,
                )
            )
        log.info("NVD: %d incidents", len(incidents))
        return incidents


def _english_description(cve: dict) -> str:
    for d in cve.get("descriptions", []):
        if d.get("lang") == "en":
            return d.get("value", "")
    return ""


def _best_cvss(cve: dict) -> tuple[float, str]:
    """Prefer CVSS v3.1, fall back to v3.0, then v2. Returns (score, label)."""
    metrics = cve.get("metrics", {})
    for key in ("cvssMetricV31", "cvssMetricV30", "cvssMetricV2"):
        if metrics.get(key):
            data = metrics[key][0].get("cvssData", {})
            return float(data.get("baseScore", 0.0)), data.get("baseSeverity", "")
    return 0.0, ""


def _parse_date(value: str | None) -> date:
    if not value:
        return date.today()
    try:
        return datetime.fromisoformat(value.replace("Z", "")).date()
    except ValueError:
        return date.today()
