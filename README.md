# Observatoire des cybermenaces (Cyber Threat Observatory)

Observatoire *data-driven* des cybermenaces visant les PME au Maroc, réalisé pendant un
stage de Projet de Fin d'Année (juillet–août 2026) au CMRPI – Espace Maroc Cyberconfiance
(EMC), dans le cadre de la filière Big Data Engineering de l'EIDIA (Université Euromed de Fès).

Le pipeline collecte chaque jour des indicateurs de menaces publics. Il les classe selon la
taxonomie du guide de bonnes pratiques CMRPI/AUSIM, les stocke dans PostgreSQL et
Elasticsearch, puis en tire des statistiques et une prévision de tendance. Les résultats sont
restitués par une API REST, un tableau de bord web et des rapports sectoriels PDF.

📘 Explication détaillée de tout le projet : [docs/PROJET_DETAILLE.md](docs/PROJET_DETAILLE.md)

![Dashboard](docs/dashboard.png)

```
  Sources (4 flux)            Collecte            Stockage                 Restitution
 ┌────────────────┐    ┌──────────────────┐    ┌──────────────┐    ┌──────────────────────┐
 │ URLhaus        │    │ scrapers/        │    │ PostgreSQL   │    │ API Django REST      │
 │ MalwareBazaar  │───▶│ taxonomy.py      │───▶│ Elasticsearch│───▶│ Dashboard React      │
 │ NIST NVD       │    │ Airflow (DAG 6h) │    │  └▶ Kibana   │    │ Rapports PDF         │
 │ AlienVault OTX │    └──────────────────┘    └──────┬───────┘    └──────────▲───────────┘
 └────────────────┘                                   └─▶ analysis/stats.py ──┘
                                                          analysis/predict.py
```

## Les trois jalons du stage

| Jalon | Contenu | Point d'entrée |
|---|---|---|
| **1 — Collecte** | 4 scrapers, taxonomie CMRPI/AUSIM (4 catégories de motif, 10 vecteurs du guide + `vulnerability` pour les CVE), schéma unifié, audit HTTP du catalogue de sources | `python run_phase1.py` |
| **2 — Pipeline ETL** | Docker Compose (PostgreSQL, Elasticsearch, Kibana, Airflow), DAG `observatoire_ingest` de 8 tâches, chargement idempotent, statistiques, prévision | `docker compose up -d` |
| **3 — Portail** | API Django REST (8 endpoints), dashboard React + Recharts en un seul fichier HTML, rapports sectoriels ReportLab | `python api/manage.py runserver` |

Pendant le stage, chaque jalon était livré dans un dossier séparé (`observatoire_phase1/2/3`),
chaque phase reprenant la précédente. Ce dépôt les regroupe en une seule arborescence.

## Arborescence

```
taxonomy.py            catégories (ludique, cupide, terroriste, strategique), vecteurs, règles de classement
models.py              dataclasses Incident et SourceRecord (schéma unifié)
config.py              lecture des clés API depuis .env
scrapers/              urlhaus.py, malwarebazaar.py, nvd.py, otx.py (+ base.py : retries, limite de débit)
webography_audit.py    audit HTTP des sources -> sources_catalog.csv
run_phase1.py          Jalon 1 : audit + collecte -> output/incidents.csv, incidents.json, sources_catalog.csv
sql/schema.sql         table incidents + index UNIQUE (source, indicator)
etl/                   load_postgres.py (ON CONFLICT DO NOTHING), load_elastic.py (_id déterministe)
dags/                  observatoire_ingest_dag.py : extract_X >> load_X pour les 4 flux, 06:00 UTC
run_etl_local.py       même chaîne que le DAG, sans Airflow
analysis/              stats.py (agrégations), predict.py (régression linéaire + jour de la semaine)
api/                   projet Django observatoire_api, app incidents_api, dashboard/index.html
reports/               generate_report.py (PDF ReportLab, option --sector)
load_sample.py         charge le jeu d'exemple dans PostgreSQL (et Elasticsearch)
tools/defang.py        défangage des indicateurs des jeux d'exemple
data/                  sample_incidents.csv.gz, phase1_sample/ (sortie d'exemple du Jalon 1)
docs/                  capture du dashboard, exemple de rapport PDF
tests/                 tests pytest
```

## Démarrage rapide

Prérequis : Python 3.10+ et Docker Desktop.

```bash
pip install -r requirements.txt
cp .env.example .env          # puis renseigner les clés API (voir ci-dessous)

# 1. Stockage + orchestration
docker compose up -d          # PostgreSQL :5432, Elasticsearch :9200, Kibana :5601, Airflow :8080

# 2. Données : jeu d'exemple et/ou collecte en direct
python load_sample.py --elastic
python run_etl_local.py

# 3. API (terminal 1) et dashboard (terminal 2)
cd api && python manage.py runserver 8000
cd api/dashboard && python -m http.server 8001     # puis ouvrir http://localhost:8001

# 4. Rapport PDF
python reports/generate_report.py                  # -> reports/output/rapport_sectoriel.pdf
python reports/generate_report.py --sector bfsi --out reports/output/rapport_bfsi.pdf
```

**Airflow** tourne en mode `standalone`. L'utilisateur est `admin`, et le mot de passe est
généré au premier démarrage :
`docker compose exec airflow cat /opt/airflow/standalone_admin_password.txt`.
Le DAG `observatoire_ingest` s'exécute chaque jour à 06:00 UTC, avec 2 tentatives espacées
de 5 minutes. Si un port est déjà occupé, changez `PG_PORT` ou `AIRFLOW_PORT` dans `.env`.

**Clés API** (gratuites) :

| Variable | Où l'obtenir | Obligatoire |
|---|---|---|
| `ABUSE_CH_AUTH_KEY` | https://auth.abuse.ch/ (URLhaus + MalwareBazaar) | oui pour ces deux flux |
| `NVD_API_KEY` | https://nvd.nist.gov/developers/request-an-api-key | non (débit réduit sans clé) |
| `OTX_API_KEY` | https://otx.alienvault.com/ → Settings → API Integration | oui pour OTX |

Un flux sans clé est ignoré et l'absence est journalisée. Les autres flux continuent.

## Taxonomie et schéma unifié

Chaque enregistrement de flux devient un `Incident` :

| Champ | Description |
|---|---|
| `id` | identifiant unique |
| `source` | `urlhaus`, `malwarebazaar`, `cve_nvd`, `otx` |
| `date_observed` | date d'observation ou de publication |
| `threat_category` | motif selon le guide : `ludique`, `cupide`, `terroriste`, `strategique` (ou `inconnu`) |
| `threat_vector` | `phishing`, `ransomware`, `malware`, `spoofing`, `credential_stuffing`, `data_exfiltration`, `social_engineering`, `mobile_risk`, `email_threat`, `supply_chain`, `vulnerability`, `other` |
| `severity` | 0–4 (score CVSS ramené à cette échelle pour les CVE) |
| `indicator` | URL, hash SHA-256, identifiant CVE ou identifiant de pulse OTX |
| `description` | description textuelle |
| `raw_payload` | enregistrement brut d'origine, conservé pour l'audit |

Le modèle comporte aussi `sector`, `region`, `risk_origin` et `ingested_at`, prévus pour
l'enrichissement.

Le classement repose sur des règles de mots-clés explicites (`taxonomy.VECTOR_KEYWORDS`,
la première règle qui correspond l'emporte). Il n'y a pas d'apprentissage automatique :
chaque classement est traçable. Par exemple, « ransom » dans les tags donne le vecteur
`ransomware`. Le motif découle du vecteur : malware, phishing, ransomware ou credential
stuffing → *cupide* ; vulnérabilité ou chaîne d'approvisionnement → *stratégique*.

## API REST

| Endpoint | Rôle |
|---|---|
| `/api/summary/` | indicateurs clés : total, vecteur dominant, tendance |
| `/api/incidents/` | liste paginée, filtrable par `source`, `threat_vector`, `threat_category`, `severity` (+ `search`, `ordering`) |
| `/api/stats/by_vector/` | répartition par vecteur (nombre et pourcentage) |
| `/api/stats/by_category/` | répartition par catégorie |
| `/api/stats/daily/` | incidents par jour (filtre optionnel `?vector=`) |
| `/api/stats/severity/` | profil de sévérité par vecteur |
| `/api/stats/weekly/` | agrégats hebdomadaires |
| `/api/predict/` | prévision à 14 jours (filtre optionnel `?vector=`) |

`/api/predict/` répond toujours **HTTP 200**. Quand un vecteur a moins de 14 jours
d'historique, la réponse porte `{"status": "insufficient_data"}`, et le dashboard affiche un
message clair plutôt qu'une erreur.

En plus de ces 8 endpoints, `/api/export/csv/` et `/api/export/pdf/` alimentent les boutons
de téléchargement du dashboard.

**Une seule source de vérité.** L'API, le dashboard et le PDF appellent les mêmes fonctions
de `analysis/stats.py` et `analysis/predict.py`. Un chiffre du dashboard est donc toujours
identique au chiffre du rapport.

## Résultats (jeu d'exemple `data/sample_incidents.csv.gz`)

Tous les chiffres ci-dessous ont été mesurés sur le jeu d'exemple : 2 660 incidents collectés
par le pipeline entre le 5 mai et le 14 juillet 2026, sur 27 jours distincts.

| Source | Incidents |
|---|---|
| NIST NVD (`cve_nvd`) | 1 473 |
| URLhaus | 1 009 |
| MalwareBazaar | 90 |
| AlienVault OTX | 88 |

| Vecteur | Incidents | % |
|---|---|---|
| vulnerability | 1 474 | 55,4 |
| malware | 1 106 | 41,6 |
| phishing | 35 | 1,3 |
| credential_stuffing | 15 | 0,6 |
| ransomware | 12 | 0,5 |
| social_engineering | 7 | 0,3 |
| data_exfiltration | 4 | 0,2 |
| mobile_risk, supply_chain, email_threat | 2 chacun | 0,1 |
| spoofing | 1 | < 0,1 |

- **Catégories** : stratégique 1 476 (55,5 %), cupide 1 184 (44,5 %). Aucun incident
  *ludique* ni *terroriste* : aucune des quatre sources ne produit d'indicateurs de ces motifs.
- **Sévérité** : niveau 0 : 212 ; 1 : 50 ; 2 : 1 080 ; 3 : 1 191 ; 4 : 127.
- **Idempotence** : un premier chargement insère 2 660 lignes. Un second chargement immédiat
  n'en insère aucune et ignore les 2 660 doublons. Elasticsearch contient alors exactement
  2 660 documents.
- **Prévision à 14 jours** :

| Série | Historique | Résultat |
|---|---|---|
| Agrégat | 27 jours | +40,04 incidents/semaine, MAE 105,68 |
| phishing | 20 jours | +0,20 incident/semaine, MAE 0,65 |
| credential_stuffing | 13 jours | refusée (`insufficient_data`) |
| malware | 10 jours | refusée (`insufficient_data`) |
| vulnerability | 9 jours | refusée (`insufficient_data`) |
| ransomware | 9 jours | refusée (`insufficient_data`) |

La MAE de l'agrégat est élevée par rapport à la tendance : les volumes journaliers sont
très irréguliers. La tendance est donc un ordre de grandeur, pas une projection certaine.

Les indicateurs d'exemple sont défangés et viennent de flux publics (URLhaus, MalwareBazaar, NVD, OTX).

## Tests

```bash
pytest -q
```

Les tests n'ont besoin ni de base de données ni de réseau. Ils couvrent :
- le classement taxonomique et le mapping CVSS → sévérité ;
- la normalisation URLhaus ;
- le seuil de 14 jours de la prévision ;
- la stabilité des `_id` Elasticsearch entre deux collectes ;
- le défangage et la cohérence du jeu d'exemple.

## Améliorations après le stage

Les points suivants ont été ajoutés après le stage (décembre 2026) et ne font pas partie du
travail rendu pendant celui-ci :

- **Doublons Elasticsearch corrigés.** L'`_id` des documents était l'UUID de l'incident, qui
  change à chaque collecte. Un incident déjà vu était ignoré par PostgreSQL mais dupliqué
  dans Elasticsearch. L'`_id` est maintenant dérivé de `(source, indicator)`, la même clé que
  l'index unique PostgreSQL.
- **API URLhaus avec clé.** abuse.ch a retiré l'export CSV sans clé le 21 octobre 2026
  (HTTP 410). Le scraper utilise désormais l'API JSON avec l'`Auth-Key` abuse.ch.
- **Versions CDN fixées dans le dashboard.** Sans version fixe, `@babel/standalone` est passé
  à la v8, incompatible avec la page. `prop-types` est désormais chargé avant Recharts.
- **Tests et CI.** 17 tests pytest, exécutés par GitHub Actions à chaque push, avec un
  `manage.py check` de Django.
- **Jeu d'exemple public.** Les indicateurs sont défangés (`tools/defang.py`), le champ
  `raw_payload` est retiré, et `load_sample.py` charge le jeu en une commande.
- **Ports Docker configurables** (`PG_PORT`, `AIRFLOW_PORT`). En local, Airflow tourne sur le
  port 8081.
- **Dépôt unique** regroupant les trois jalons.

## Limites

- Les flux sont internationaux : le champ `sector` vaut `unknown` pour les incidents
  collectés. `--sector` change la portée affichée dans le rapport, mais le vrai ciblage
  sectoriel attend des données de PME marocaines.
- La répartition observée reflète la composition des flux publics, pas la fréquence réelle
  des attaques contre les PME marocaines.
- La prévision est volontairement simple et interprétable. Sa MAE est calculée sur les
  données d'entraînement.
- La pile Docker est une configuration de développement : sécurité Elasticsearch désactivée,
  Airflow en mode `standalone`, `DEBUG` Django activé.

## Auteure

**Marwa Hanini** — [GitHub @HANINIMarwa](https://github.com/HANINIMarwa) ·
[LinkedIn](https://www.linkedin.com/in/marwa-hanini-9421663b5)
