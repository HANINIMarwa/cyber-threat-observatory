"""
etl/load_postgres.py
--------------------
Load Incident records into PostgreSQL, idempotently.

Uses ON CONFLICT DO NOTHING against the (source, indicator) unique index, so
re-running a DAG never duplicates rows — the property that makes the pipeline
safe to schedule hourly/daily without bookkeeping.

DSN comes from OBS_PG_DSN (set in docker-compose for Airflow, or in your .env
for local runs). Example: postgresql://observatoire:observatoire@localhost:5432/observatoire
"""

from __future__ import annotations

import os
import json
import logging

import psycopg2
from psycopg2.extras import execute_values

from models import Incident

log = logging.getLogger("observatoire.etl.postgres")

DSN = os.getenv("OBS_PG_DSN", "postgresql://observatoire:observatoire@localhost:5432/observatoire")

INSERT_SQL = """
INSERT INTO incidents
    (id, source, date_observed, threat_category, threat_vector,
     sector, region, severity, risk_origin, indicator, description, raw_payload)
VALUES %s
ON CONFLICT (source, indicator) WHERE indicator IS NOT NULL
DO NOTHING
"""


def load_incidents(incidents: list[Incident]) -> int:
    """Insert incidents; returns number of NEW rows actually inserted."""
    if not incidents:
        return 0
    rows = [
        (
            i.id, i.source, i.date_observed, i.threat_category.value,
            i.threat_vector.value, i.sector.value, i.region, i.severity,
            i.risk_origin.value, i.indicator, i.description,
            json.dumps(i.raw_payload, ensure_ascii=False, default=str),
        )
        for i in incidents
    ]
    with psycopg2.connect(DSN) as conn:
        with conn.cursor() as cur:
            before = _count(cur)
            execute_values(cur, INSERT_SQL, rows)
            after = _count(cur)
    inserted = after - before
    log.info("Postgres: %d new rows (%d duplicates skipped)", inserted, len(rows) - inserted)
    return inserted


def _count(cur) -> int:
    cur.execute("SELECT count(*) FROM incidents")
    return cur.fetchone()[0]
