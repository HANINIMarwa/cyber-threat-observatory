"""
dags/observatoire_ingest_dag.py
-------------------------------
Airflow DAG: pull every live feed on a daily schedule, then load results into
PostgreSQL and Elasticsearch.

Design decisions worth defending in the rapport:
- ONE TASK PER FEED (not one big task) -> if OTX is down, URLhaus/NVD still land,
  and Airflow retries only the failed feed.
- Extract tasks pass incidents to load tasks via XCom as plain dicts (JSON-safe).
- Loads are idempotent (ON CONFLICT in Postgres, _id overwrite in ES), so the DAG
  is safe to re-run or backfill without duplicating data.

Schedule: daily at 06:00 UTC. Adjust to hourly later if a feed justifies it.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, date

# project modules are mounted at /opt/airflow/project (see docker-compose.yml)
sys.path.insert(0, "/opt/airflow/project")

from airflow import DAG
from airflow.operators.python import PythonOperator

DEFAULT_ARGS = {
    "owner": "observatoire",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

FEEDS = ["urlhaus", "malwarebazaar", "nvd", "otx"]


def _get_scraper(feed: str):
    if feed == "urlhaus":
        from scrapers.urlhaus import URLhausScraper
        return URLhausScraper()
    if feed == "malwarebazaar":
        from scrapers.malwarebazaar import MalwareBazaarScraper
        return MalwareBazaarScraper()
    if feed == "nvd":
        from scrapers.nvd import NVDScraper
        return NVDScraper(days_back=2)   # daily schedule -> small window + overlap
    if feed == "otx":
        from scrapers.otx import OTXScraper
        return OTXScraper()
    raise ValueError(feed)


def extract(feed: str, **context):
    """Pull one feed, push incident dicts to XCom."""
    scraper = _get_scraper(feed)
    incidents = scraper.fetch(limit=500)
    rows = [i.to_row() for i in incidents]
    context["ti"].xcom_push(key="incidents", value=rows)
    return len(rows)


def _rows_to_incidents(rows: list[dict]):
    import json
    from models import Incident
    from taxonomy import ThreatCategory, ThreatVector, RiskOrigin, Sector
    out = []
    for r in rows:
        out.append(Incident(
            id=r["id"],
            source=r["source"],
            date_observed=date.fromisoformat(r["date_observed"]),
            threat_category=ThreatCategory(r["threat_category"]),
            threat_vector=ThreatVector(r["threat_vector"]),
            sector=Sector(r["sector"]),
            region=r.get("region"),
            severity=int(r["severity"]),
            risk_origin=RiskOrigin(r["risk_origin"]),
            indicator=r.get("indicator"),
            description=r.get("description", ""),
            raw_payload=json.loads(r.get("raw_payload") or "{}"),
            ingested_at=r.get("ingested_at"),
        ))
    return out


def load(feed: str, **context):
    """Read the feed's XCom rows and load into Postgres + Elasticsearch."""
    rows = context["ti"].xcom_pull(task_ids=f"extract_{feed}", key="incidents") or []
    incidents = _rows_to_incidents(rows)
    from etl.load_postgres import load_incidents as pg_load
    from etl.load_elastic import load_incidents as es_load
    pg_new = pg_load(incidents)
    es_ok = es_load(incidents)
    return {"postgres_new": pg_new, "elastic_indexed": es_ok}


with DAG(
    dag_id="observatoire_ingest",
    description="Ingestion quotidienne des flux cybermenaces (CMRPI Projet N°11)",
    default_args=DEFAULT_ARGS,
    start_date=datetime(2026, 7, 1),
    schedule="0 6 * * *",
    catchup=False,
    tags=["observatoire", "cmrpi"],
) as dag:
    for feed in FEEDS:
        t_extract = PythonOperator(
            task_id=f"extract_{feed}",
            python_callable=extract,
            op_kwargs={"feed": feed},
        )
        t_load = PythonOperator(
            task_id=f"load_{feed}",
            python_callable=load,
            op_kwargs={"feed": feed},
        )
        t_extract >> t_load
