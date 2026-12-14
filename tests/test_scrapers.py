import json
from datetime import date

from scrapers.nvd import cvss_to_severity, _best_cvss
from scrapers.urlhaus import to_incident
from taxonomy import ThreatCategory, ThreatVector


def test_cvss_mapping_bounds():
    assert [cvss_to_severity(s) for s in (0.0, 0.1, 3.9, 4.0, 6.9, 7.0, 8.9, 9.0, 10.0)] == \
        [0, 1, 1, 2, 2, 3, 3, 4, 4]


def test_best_cvss_prefers_v31():
    cve = {"metrics": {
        "cvssMetricV2": [{"cvssData": {"baseScore": 5.0}}],
        "cvssMetricV31": [{"cvssData": {"baseScore": 9.8, "baseSeverity": "CRITICAL"}}],
    }}
    assert _best_cvss(cve) == (9.8, "CRITICAL")


def test_urlhaus_normalisation():
    entry = {"url": "http://198.51.100.7/x", "url_status": "online",
             "date_added": "2026-12-14 20:47:05 UTC",
             "threat": "malware_download", "tags": ["elf", "mozi"]}
    inc = to_incident(entry)
    assert inc.source == "urlhaus"
    assert inc.date_observed == date(2026, 12, 14)
    assert inc.threat_vector == ThreatVector.MALWARE
    assert inc.threat_category == ThreatCategory.CUPIDE
    assert inc.severity == 3
    assert inc.indicator == "http://198.51.100.7/x"


def test_urlhaus_null_tags_offline():
    inc = to_incident({"url": "http://x", "url_status": "offline", "tags": None,
                       "threat": "malware_download", "date_added": None})
    assert inc.severity == 2
    assert inc.date_observed == date.today()


def test_to_row_is_flat_and_json_safe():
    row = to_incident({"url": "http://x", "tags": ["phishing"], "threat": "",
                       "date_added": "2026-07-01 00:00:00 UTC"}).to_row()
    assert row["threat_vector"] == "phishing"
    assert row["date_observed"] == "2026-07-01"
    json.loads(row["raw_payload"])


def test_elastic_doc_id_is_stable_across_runs():
    from etl.load_elastic import doc_id
    entry = {"url": "http://x/y", "threat": "", "tags": [], "date_added": None}
    a, b = to_incident(entry), to_incident(entry)
    assert a.id != b.id                    # nouvel uuid à chaque collecte…
    assert doc_id(a) == doc_id(b)          # …mais même document Elasticsearch
