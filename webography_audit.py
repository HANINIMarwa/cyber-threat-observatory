"""
webography_audit.py
-------------------
Walks the CMRPI/AUSIM guide's webography (page 50) plus the live feeds and case
studies, checks each URL, and produces the sources_catalog. This is the artifact
that proves to your encadrants you evaluated the guide's 2018 sources critically
instead of assuming they are still current.

A source is:
  active  -> HTTP 200
  dead    -> 4xx/5xx or connection error
  stale   -> reachable but flagged by hand as outdated (pre-decided in SOURCES)
"""

from __future__ import annotations

import csv
import logging

import requests

from models import SourceRecord

log = logging.getLogger("observatoire.webography")

# (name, type, url, hand-note). type in: webography | live_feed | case_study | questionnaire
SOURCES: list[tuple[str, str, str, str]] = [
    # --- Guide webography (page 50) ---
    ("LeNetExpert – stats numériques", "webography",
     "http://www.lenetexpert.fr/les-statistiques-du-numerique-usages-risques-cybercriminalite/", ""),
    ("Rex Mundi (Wikipedia)", "webography",
     "https://fr.wikipedia.org/wiki/Rex_Mundi", "case study reference"),
    ("Symantec 2012 release", "webography",
     "https://www.symantec.com/fr/fr/about/news/release/article.jsp?prid=20120626_01", "dated 2012"),
    ("ITU News 2010", "webography",
     "https://www.itu.int/net/itunews/issues/2010/09/20-fr.aspx", "known dead"),
    ("Norton – Sandra story", "webography",
     "http://ca-fr.norton.com/cybercrime-stories-sandra/article", "social-engineering example"),
    # --- Live feeds (what actually gets a DAG) ---
    ("Abuse.ch URLhaus", "live_feed", "https://urlhaus-api.abuse.ch/", "needs Auth-Key"),
    ("Abuse.ch MalwareBazaar", "live_feed", "https://bazaar.abuse.ch/api/", "needs Auth-Key"),
    ("NIST NVD", "live_feed", "https://services.nvd.nist.gov/rest/json/cves/2.0", "api key optional"),
    ("AlienVault OTX", "live_feed", "https://otx.alienvault.com/api", "needs API key"),
    # --- Case studies (manual, for report narrative) ---
    ("CNSS breach 2025", "case_study",
     "https://www.resecurity.com/blog/article/cybercriminals-attacked-national-social-security-fund-of-morocco-millions-of-digital-identities-at-risk-of-data-breach", "Moroccan pilot case"),
    ("Verizon DBIR 2026", "case_study",
     "https://www.verizon.com/business/resources/reports/dbir/", "SMB stats"),
]


def audit(records: list[tuple[str, str, str, str]] = SOURCES,
          timeout: int = 15) -> list[SourceRecord]:
    results: list[SourceRecord] = []
    session = requests.Session()
    session.headers.update({"User-Agent": "CMRPI-Observatoire/1.0 (PFA 2026)"})

    for name, stype, url, note in records:
        rec = SourceRecord(name=name, type=stype, url=url, note=note)
        try:
            # HEAD first (cheap); fall back to GET if HEAD is not allowed
            resp = session.head(url, timeout=timeout, allow_redirects=True)
            if resp.status_code >= 400:
                resp = session.get(url, timeout=timeout, allow_redirects=True, stream=True)
            rec.http_code = resp.status_code
            rec.status = "active" if resp.status_code < 400 else "dead"
        except requests.RequestException as exc:
            rec.status = "dead"
            rec.note = (note + f" | {type(exc).__name__}").strip(" |")
        log.info("[%s] %s -> %s", rec.status, name, rec.http_code)
        results.append(rec)
    return results


def write_catalog(records: list[SourceRecord], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].to_row().keys()))
        writer.writeheader()
        for r in records:
            writer.writerow(r.to_row())
    log.info("Wrote sources catalog: %s (%d rows)", path, len(records))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    recs = audit()
    write_catalog(recs, "output/sources_catalog.csv")
