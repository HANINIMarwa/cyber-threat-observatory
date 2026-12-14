"""
run_phase1.py
-------------
Phase-1 (Semaine 1-2) orchestrator.

Goal of this phase is NOT the production pipeline (that's Airflow in Semaine 3).
The goal is to PROVE the sources work and produce real sample extracts that validate
the schema and taxonomy. This script:

  1. audits the webography + feeds  -> output/sources_catalog.csv
  2. runs every scraper             -> output/incidents.csv + output/incidents.json
  3. prints a quick taxonomy breakdown so you can sanity-check the tagging

Run:  python run_phase1.py
Keys are optional but feeds without a key will be skipped/rejected (logged clearly).
"""

from __future__ import annotations

import os
import csv
import json
import logging
from collections import Counter

import config
from models import Incident
from webography_audit import audit, write_catalog
from scrapers.urlhaus import URLhausScraper
from scrapers.malwarebazaar import MalwareBazaarScraper
from scrapers.nvd import NVDScraper
from scrapers.otx import OTXScraper

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("observatoire.phase1")

SCRAPERS = [URLhausScraper, MalwareBazaarScraper, NVDScraper, OTXScraper]


def collect_incidents(limit: int) -> list[Incident]:
    incidents: list[Incident] = []
    for scraper_cls in SCRAPERS:
        scraper = scraper_cls()
        try:
            incidents.extend(scraper.fetch(limit=limit))
        except Exception as exc:  # one bad feed must not kill the run
            log.error("%s failed: %s", scraper_cls.__name__, exc)
    return incidents


def write_incidents(incidents: list[Incident], out_dir: str) -> None:
    if not incidents:
        log.warning("No incidents collected — check your API keys / network access.")
        return
    rows = [i.to_row() for i in incidents]

    csv_path = os.path.join(out_dir, "incidents.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    json_path = os.path.join(out_dir, "incidents.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)

    log.info("Wrote %d incidents -> %s , %s", len(incidents), csv_path, json_path)


def print_breakdown(incidents: list[Incident]) -> None:
    if not incidents:
        return
    by_source = Counter(i.source for i in incidents)
    by_vector = Counter(i.threat_vector.value for i in incidents)
    by_category = Counter(i.threat_category.value for i in incidents)
    print("\n=== Phase-1 sample breakdown ===")
    print("By source:  ", dict(by_source))
    print("By vector:  ", dict(by_vector))
    print("By category:", dict(by_category))


def main() -> None:
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)

    log.info("Step 1/2 — auditing sources ...")
    catalog = audit()
    write_catalog(catalog, os.path.join(config.OUTPUT_DIR, "sources_catalog.csv"))

    log.info("Step 2/2 — scraping live feeds ...")
    incidents = collect_incidents(limit=config.DEFAULT_LIMIT)
    write_incidents(incidents, config.OUTPUT_DIR)
    print_breakdown(incidents)


if __name__ == "__main__":
    main()
