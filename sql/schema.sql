-- schema.sql — Observatoire des cybermenaces (Phase 2)
-- Mirrors the Phase-1 dataclasses exactly (models.py).

CREATE TABLE IF NOT EXISTS incidents (
    id              UUID PRIMARY KEY,
    source          TEXT NOT NULL,               -- urlhaus | malwarebazaar | cve_nvd | otx | manual_case_study | survey
    date_observed   DATE NOT NULL,
    threat_category TEXT NOT NULL,               -- ludique | cupide | terroriste | strategique | inconnu
    threat_vector   TEXT NOT NULL,               -- phishing | ransomware | ... (taxonomy.py)
    sector          TEXT NOT NULL DEFAULT 'unknown',
    region          TEXT,
    severity        SMALLINT NOT NULL DEFAULT 0 CHECK (severity BETWEEN 0 AND 4),
    risk_origin     TEXT NOT NULL DEFAULT 'externe',
    indicator       TEXT,                        -- IOC: URL, hash, IP, CVE id
    description     TEXT,
    raw_payload     JSONB,
    ingested_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Dedup guard: same indicator from same source should not be inserted twice.
CREATE UNIQUE INDEX IF NOT EXISTS uq_incident_source_indicator
    ON incidents (source, indicator) WHERE indicator IS NOT NULL;

CREATE INDEX IF NOT EXISTS ix_incidents_date    ON incidents (date_observed);
CREATE INDEX IF NOT EXISTS ix_incidents_vector  ON incidents (threat_vector);
CREATE INDEX IF NOT EXISTS ix_incidents_sector  ON incidents (sector);

CREATE TABLE IF NOT EXISTS sme_maturity_responses (
    id            UUID PRIMARY KEY,
    sme_id        TEXT NOT NULL,                 -- anonymized identifier
    submitted_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    sector        TEXT NOT NULL DEFAULT 'unknown',
    dimension     TEXT NOT NULL,                 -- organisation | gestion_des_risques | controle_acces | sensibilisation | ...
    score         SMALLINT NOT NULL CHECK (score BETWEEN 0 AND 4)
);

CREATE TABLE IF NOT EXISTS sources_catalog (
    name         TEXT PRIMARY KEY,
    type         TEXT NOT NULL,                  -- live_feed | case_study | questionnaire | webography
    url          TEXT,
    status       TEXT NOT NULL DEFAULT 'unknown',
    http_code    INT,
    last_checked DATE,
    note         TEXT
);
