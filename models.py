"""
models.py
---------
Phase-1 data models as dataclasses.

We deliberately use dataclasses (not the ORM yet) for Semaine 1-2: the goal of this
phase is to VALIDATE the schema by producing real sample extracts as CSV/JSON, not to
stand up the databases. The SQLAlchemy / Django models come in Semaine 3 and will mirror
these fields exactly.
"""

from __future__ import annotations

import uuid
import json
from dataclasses import dataclass, field, asdict
from datetime import date, datetime

from taxonomy import ThreatCategory, ThreatVector, RiskOrigin, Sector


@dataclass
class Incident:
    """Central fact record. One row per observed threat indicator or event."""

    source: str                                   # otx | urlhaus | malwarebazaar | cve_nvd | manual_case_study
    date_observed: date
    threat_category: ThreatCategory
    threat_vector: ThreatVector
    description: str
    severity: int = 0                             # 0-4, aligned with the guide's maturity scale
    sector: Sector = Sector.UNKNOWN
    region: str | None = None                     # Moroccan region, or None if international/unknown
    risk_origin: RiskOrigin = RiskOrigin.EXTERNE
    indicator: str | None = None                  # the IOC itself: URL, hash, IP, CVE id
    raw_payload: dict = field(default_factory=dict)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    ingested_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_row(self) -> dict:
        """Flat dict suitable for CSV (enums -> values, payload -> JSON string)."""
        d = asdict(self)
        d["threat_category"] = self.threat_category.value
        d["threat_vector"] = self.threat_vector.value
        d["sector"] = self.sector.value
        d["risk_origin"] = self.risk_origin.value
        d["date_observed"] = self.date_observed.isoformat()
        d["raw_payload"] = json.dumps(self.raw_payload, ensure_ascii=False)
        return d


@dataclass
class SourceRecord:
    """One row of the sources_catalog: provenance + health of every source."""

    name: str
    type: str                # live_feed | case_study | questionnaire | webography
    url: str
    status: str = "unknown"  # active | dead | stale | unknown
    http_code: int | None = None
    last_checked: str = field(default_factory=lambda: date.today().isoformat())
    note: str = ""

    def to_row(self) -> dict:
        return asdict(self)
