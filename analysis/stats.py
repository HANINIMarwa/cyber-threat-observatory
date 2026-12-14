"""
analysis/stats.py
-----------------
Descriptive statistics on the incidents table — the numbers that feed the
"rapports sectoriels" and the dashboard.

Reads from Postgres into Pandas. Each function returns a DataFrame so the same
code serves the CLI (print), the report generator (tables), and later the Django
API (JSON via .to_dict()).

Run standalone:  python -m analysis.stats
"""

from __future__ import annotations

import os
import warnings

import pandas as pd
import psycopg2

DSN = os.getenv("OBS_PG_DSN", "postgresql://observatoire:observatoire@localhost:5432/observatoire")


def _read(sql: str, params=None) -> pd.DataFrame:
    # pandas warns on raw DBAPI connections; psycopg2 works fine for read-only
    # SELECTs, and avoiding SQLAlchemy keeps the dependency list short.
    with psycopg2.connect(DSN) as conn, warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy")
        return pd.read_sql(sql, conn, params=params)


def incidents_df() -> pd.DataFrame:
    """Full incidents table as a DataFrame (for ad-hoc exploration / ML)."""
    return _read("SELECT * FROM incidents")


def by_vector() -> pd.DataFrame:
    """Threat frequency by vector — the headline chart."""
    return _read("""
        SELECT threat_vector, count(*) AS n,
               round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct
        FROM incidents GROUP BY threat_vector ORDER BY n DESC
    """)


def by_category() -> pd.DataFrame:
    return _read("""
        SELECT threat_category, count(*) AS n
        FROM incidents GROUP BY threat_category ORDER BY n DESC
    """)


def daily_counts(vector: str | None = None) -> pd.DataFrame:
    """Time series of incidents per day, optionally for one vector.
    This is the input of the trend model in analysis/predict.py."""
    if vector:
        return _read("""
            SELECT date_observed AS ds, count(*) AS y
            FROM incidents WHERE threat_vector = %s
            GROUP BY date_observed ORDER BY date_observed
        """, (vector,))
    return _read("""
        SELECT date_observed AS ds, count(*) AS y
        FROM incidents GROUP BY date_observed ORDER BY date_observed
    """)


def severity_profile() -> pd.DataFrame:
    """Distribution of severity (0-4) per vector — feeds the risk heatmap."""
    return _read("""
        SELECT threat_vector, severity, count(*) AS n
        FROM incidents GROUP BY threat_vector, severity
        ORDER BY threat_vector, severity
    """)


def weekly_summary() -> pd.DataFrame:
    """Week-over-week volumes — the 'is it getting worse?' table for reports."""
    return _read("""
        SELECT date_trunc('week', date_observed)::date AS week,
               threat_vector, count(*) AS n
        FROM incidents GROUP BY week, threat_vector ORDER BY week
    """)


if __name__ == "__main__":
    print("=== By vector ===");    print(by_vector().to_string(index=False))
    print("\n=== By category ==="); print(by_category().to_string(index=False))
    print("\n=== Severity profile ==="); print(severity_profile().to_string(index=False))
