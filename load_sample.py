"""
load_sample.py
--------------
Charge le jeu de démonstration data/sample_incidents.csv.gz (2 660 incidents réels
collectés par le pipeline entre mai et juillet 2026, 27 jours d'historique) dans
PostgreSQL et, en option, Elasticsearch.

Utile pour tester l'API, le dashboard, les rapports et la prévision (seuil de
14 jours) sans attendre plusieurs semaines d'ingestion. Réutilise les loaders ETL :
le chargement est donc idempotent comme le reste du pipeline.

Usage:
    python load_sample.py               # PostgreSQL seulement
    python load_sample.py --elastic     # + Elasticsearch
"""

from __future__ import annotations

import argparse
import csv
import gzip
import logging
from datetime import date
from pathlib import Path

import config  # noqa: F401  (charge .env)
from models import Incident
from taxonomy import ThreatCategory, ThreatVector, RiskOrigin, Sector

SAMPLE = Path(__file__).resolve().parent / "data" / "sample_incidents.csv.gz"

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("observatoire.sample")


def _iso(ts: str) -> str:
    """'2026-07-09 09:04:17.71+00' (format texte Postgres) -> ISO 8601 accepté par ES."""
    ts = ts.replace(" ", "T", 1)
    return ts + ":00" if ts[-3] in "+-" else ts


def read_sample(path: Path = SAMPLE) -> list[Incident]:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        return [
            Incident(
                id=r["id"],
                source=r["source"],
                date_observed=date.fromisoformat(r["date_observed"]),
                threat_category=ThreatCategory(r["threat_category"]),
                threat_vector=ThreatVector(r["threat_vector"]),
                sector=Sector(r["sector"]),
                region=r["region"] or None,
                severity=int(r["severity"]),
                risk_origin=RiskOrigin(r["risk_origin"]),
                indicator=r["indicator"] or None,
                description=r["description"],
                ingested_at=_iso(r["ingested_at"]),
            )
            for r in csv.DictReader(f)
        ]


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.add_argument("--elastic", action="store_true", help="indexer aussi dans Elasticsearch")
    args = p.parse_args()

    incidents = read_sample()
    log.info("Jeu de démonstration : %d incidents lus", len(incidents))

    from etl.load_postgres import load_incidents as pg_load
    log.info("PostgreSQL : %d nouvelles lignes", pg_load(incidents))
    if args.elastic:
        from etl.load_elastic import load_incidents as es_load
        log.info("Elasticsearch : %d documents indexés", es_load(incidents))


if __name__ == "__main__":
    main()
