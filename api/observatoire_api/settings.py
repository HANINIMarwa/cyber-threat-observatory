"""
Django settings for the Observatoire API (CMRPI – Projet N°11, Phase 3).

Minimal, dev-oriented config. Connects to the same PostgreSQL database populated
by Phase 2 (the Airflow DAG). We read the same tables — no new writes from Django.
"""

from pathlib import Path
import os
import sys

# Make Phase 1/2 modules importable (taxonomy, analysis, etc.)
BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Load .env if present
try:
    from dotenv import load_dotenv
    load_dotenv(PROJECT_ROOT / ".env")
except ImportError:
    pass

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-only-not-secret-change-in-prod")
DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["*"]  # local dev / PFA scope

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "incidents_api",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",     # CORS must be first
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "observatoire_api.urls"

TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates",
              "DIRS": [], "APP_DIRS": True, "OPTIONS": {}}]

# --- database ---
# Parse DSN from env (same one used by Phase 2 ETL) so we point at the same Postgres.
import re
DSN = os.getenv("OBS_PG_DSN", "postgresql://observatoire:observatoire@localhost:5432/observatoire")
m = re.match(r"postgresql://([^:]+):([^@]+)@([^:/]+):(\d+)/(.+)", DSN)
if not m:
    raise RuntimeError(f"Invalid OBS_PG_DSN: {DSN}")
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "USER": m.group(1), "PASSWORD": m.group(2),
        "HOST": m.group(3), "PORT": m.group(4), "NAME": m.group(5),
    }
}

# --- DRF ---
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer",
                                 "rest_framework.renderers.BrowsableAPIRenderer"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.LimitOffsetPagination",
    "PAGE_SIZE": 50,
}

# --- CORS (dashboard runs on a different port during dev) ---
CORS_ALLOW_ALL_ORIGINS = True   # dev only — restrict in prod

LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True

STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
