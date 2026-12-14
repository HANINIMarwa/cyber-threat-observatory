import sys
from pathlib import Path

# rendre les modules du projet importables (taxonomy, models, scrapers, analysis…)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
