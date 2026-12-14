"""
etl/load_elastic.py
-------------------
Index Incident records into Elasticsearch so Kibana can explore/visualize them.

The ES document _id is derived from (source, indicator) — the same key as the
Postgres unique index — so re-indexing an incident seen in a previous run is an
overwrite, not a duplicate. (Using the per-run uuid as _id, as in the first
version, duplicated every re-scraped incident in ES while Postgres skipped it.)

URL comes from OBS_ES_URL (default http://localhost:9200).
Index: incidents
"""

from __future__ import annotations

import os
import hashlib
import logging

from elasticsearch import Elasticsearch, helpers

from models import Incident

log = logging.getLogger("observatoire.etl.elastic")

ES_URL = os.getenv("OBS_ES_URL", "http://localhost:9200")
INDEX = "incidents"

MAPPING = {
    "mappings": {
        "properties": {
            "source":          {"type": "keyword"},
            "date_observed":   {"type": "date"},
            "threat_category": {"type": "keyword"},
            "threat_vector":   {"type": "keyword"},
            "sector":          {"type": "keyword"},
            "region":          {"type": "keyword"},
            "severity":        {"type": "integer"},
            "risk_origin":     {"type": "keyword"},
            "indicator":       {"type": "keyword"},
            "description":     {"type": "text"},
            "ingested_at":     {"type": "date"},
        }
    }
}


def doc_id(incident: Incident) -> str:
    """Deterministic ES _id mirroring the Postgres (source, indicator) dedup key."""
    if not incident.indicator:
        return incident.id
    key = f"{incident.source}|{incident.indicator}".encode("utf-8")
    return hashlib.sha1(key).hexdigest()


def get_client() -> Elasticsearch:
    return Elasticsearch(ES_URL)


def ensure_index(es: Elasticsearch) -> None:
    if not es.indices.exists(index=INDEX):
        es.indices.create(index=INDEX, **MAPPING)
        log.info("Created ES index '%s'", INDEX)


def load_incidents(incidents: list[Incident]) -> int:
    if not incidents:
        return 0
    es = get_client()
    ensure_index(es)
    actions = (
        {
            "_index": INDEX,
            "_id": doc_id(i),
            "_source": {
                "source": i.source,
                "date_observed": i.date_observed.isoformat(),
                "threat_category": i.threat_category.value,
                "threat_vector": i.threat_vector.value,
                "sector": i.sector.value,
                "region": i.region,
                "severity": i.severity,
                "risk_origin": i.risk_origin.value,
                "indicator": i.indicator,
                "description": i.description,
                "ingested_at": i.ingested_at,
            },
        }
        for i in incidents
    )
    ok, errors = helpers.bulk(es, actions, raise_on_error=False)
    if errors:
        log.warning("ES bulk: %d docs failed", len(errors))
    log.info("Elasticsearch: %d docs indexed", ok)
    return ok
