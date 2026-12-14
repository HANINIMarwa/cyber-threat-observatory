"""
config.py
---------
Central config. Reads secrets from environment variables (or a .env file if
python-dotenv is installed). NEVER hard-code keys here or commit them to git.

Copy .env.example to .env and fill in your keys.
"""

import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # dotenv is optional; env vars still work

ABUSE_CH_AUTH_KEY = os.getenv("ABUSE_CH_AUTH_KEY", "")
NVD_API_KEY = os.getenv("NVD_API_KEY", "")
OTX_API_KEY = os.getenv("OTX_API_KEY", "")

# Where Phase-1 sample extracts are written
OUTPUT_DIR = os.getenv("OBSERVATOIRE_OUTPUT_DIR", "output")

# Default number of records to pull per feed during Phase-1 sampling
DEFAULT_LIMIT = int(os.getenv("OBSERVATOIRE_LIMIT", "100"))
