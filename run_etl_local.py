

from __future__ import annotations

import logging

from scrapers.urlhaus import URLhausScraper
from scrapers.malwarebazaar import MalwareBazaarScraper
from scrapers.nvd import NVDScraper
from scrapers.otx import OTXScraper
from etl.load_postgres import load_incidents as pg_load
from etl.load_elastic import load_incidents as es_load

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("observatoire.etl.local")


def main() -> None:
    all_incidents = []
    for scraper_cls in (URLhausScraper, MalwareBazaarScraper, NVDScraper, OTXScraper):
        try:
            all_incidents.extend(scraper_cls().fetch(limit=500))
        except Exception as exc:
            log.error("%s failed: %s", scraper_cls.__name__, exc)

    log.info("Total scraped: %d incidents", len(all_incidents))
    pg_new = pg_load(all_incidents)
    es_ok = es_load(all_incidents)
    log.info("Done. Postgres new rows: %d | ES docs indexed: %d", pg_new, es_ok)


if __name__ == "__main__":
    main()
