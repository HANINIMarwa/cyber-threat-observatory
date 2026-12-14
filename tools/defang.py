"""
tools/defang.py
---------------
Défangage des indicateurs avant publication des jeux d'exemple (dépôt public) :
  http -> hxxp, https -> hxxps, et "." -> "[.]" dans les noms d'hôte / domaines,
de sorte qu'aucune URL ni aucun domaine ne soit cliquable ou résolu par erreur.

Usage (réécrit les fichiers d'exemple en place) :
    python -m tools.defang data/sample_incidents.csv.gz
    python -m tools.defang data/phase1_sample/incidents.csv data/phase1_sample/incidents.json
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import re
import sys
from pathlib import Path

_URL = re.compile(r"\b(https?)://([^\s/:?#\"'`<>]+)", re.IGNORECASE)
_DOMAIN = re.compile(
    r"(?<![\w\[.@/-])((?:[a-z0-9-]+\.)+"
    r"(?:com|net|org|ru|cn|io|xyz|top|info|ma|fr|de|uk|site|online|app|dev|co|biz|us|me|cc|tk|su|pw|in|br|ir|vn|shop|live|click|link))"
    r"(?![\w\[-])", re.IGNORECASE)
_IP = re.compile(r"(?<![\d.\[])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})(?![\d\]])")


def _host(host: str) -> str:
    return host.replace("[.]", ".").replace(".", "[.]")


def defang(text: str | None) -> str | None:
    """Défange toutes les URL, domaines et adresses IP d'un texte. Idempotent."""
    if not text:
        return text
    text = _URL.sub(lambda m: ("hxxps" if m.group(1).lower() == "https" else "hxxp")
                    + "://" + _host(m.group(2)), text)
    text = _DOMAIN.sub(lambda m: _host(m.group(1)), text)
    text = _IP.sub(lambda m: "[.]".join(m.groups()), text)
    return text


def _defang_csv(path: Path, drop: tuple[str, ...] = ()) -> int:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fields = [c for c in reader.fieldnames if c not in drop]
        rows = [{k: (defang(v) if k in ("indicator", "description") else v)
                 for k, v in r.items() if k in fields} for r in reader]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader(); w.writerows(rows)
    if path.suffix == ".gz":
        with gzip.GzipFile(path, "wb", compresslevel=9, mtime=0) as g:
            g.write(buf.getvalue().encode("utf-8"))
    else:
        path.write_text(buf.getvalue(), encoding="utf-8", newline="")
    return len(rows)


def _defang_json(path: Path, drop: tuple[str, ...] = ()) -> int:
    rows = json.loads(path.read_text(encoding="utf-8"))
    out = [{k: (defang(v) if k in ("indicator", "description") else v)
            for k, v in r.items() if k not in drop} for r in rows]
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return len(out)


def main(paths: list[str]) -> None:
    for p in map(Path, paths):
        # raw_payload contient l'enregistrement brut des flux (pseudonymes de
        # rapporteurs, liens, commentaires) : retiré des exemples publics.
        drop = ("raw_payload",)
        n = _defang_json(p, drop) if p.suffix == ".json" else _defang_csv(p, drop)
        print(f"{p}: {n} enregistrements défangés")


if __name__ == "__main__":
    main(sys.argv[1:])
