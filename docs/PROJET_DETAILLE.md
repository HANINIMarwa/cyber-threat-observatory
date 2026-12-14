# Observatoire des cybermenaces — explication détaillée du projet

Ce document explique le projet de bout en bout : le besoin de départ, l'architecture, chaque
module et ses choix de conception, le cheminement d'une donnée de la source au rapport PDF,
puis l'exécution, les tests, les résultats et les limites.

Pour une prise en main rapide, voir le [README](../README.md).

---

## Sommaire

1. [Contexte et problématique](#1-contexte-et-problématique)
2. [Objectifs](#2-objectifs)
3. [Vue d'ensemble de l'architecture](#3-vue-densemble-de-larchitecture)
4. [Démarche en trois jalons](#4-démarche-en-trois-jalons)
5. [Jalon 1 — Collecte et structuration](#5-jalon-1--collecte-et-structuration)
6. [Jalon 2 — Pipeline ETL industrialisé](#6-jalon-2--pipeline-etl-industrialisé)
7. [Analyse statistique et modèle prédictif](#7-analyse-statistique-et-modèle-prédictif)
8. [Jalon 3 — Portail : API, dashboard, rapports](#8-jalon-3--portail--api-dashboard-rapports)
9. [Parcours complet d'une donnée](#9-parcours-complet-dune-donnée)
10. [Jeu d'exemple et défangage](#10-jeu-dexemple-et-défangage)
11. [Tests et intégration continue](#11-tests-et-intégration-continue)
12. [Installation et exécution pas à pas](#12-installation-et-exécution-pas-à-pas)
13. [Résultats mesurés sur le jeu d'exemple](#13-résultats-mesurés-sur-le-jeu-dexemple)
14. [Sécurité et bonnes pratiques](#14-sécurité-et-bonnes-pratiques)
15. [Améliorations après le stage](#15-améliorations-après-le-stage)
16. [Limites](#16-limites)
17. [Perspectives](#17-perspectives)
18. [Glossaire](#18-glossaire)

---

## 1. Contexte et problématique

Les PME marocaines ont rarement les moyens humains et techniques de suivre les cybermenaces
qui les visent. Faute d'équipe de sécurité dédiée, elles restent exposées aux attaques à
motivation financière (rançongiciels, fraude, hameçonnage) et aux vulnérabilités logicielles
non corrigées.

Le guide de bonnes pratiques **CMRPI/AUSIM** décrit précisément ces menaces : catégories de
motif et vecteurs d'attaque. En revanche, il ne fournit pas de données chiffrées : pour les
statistiques, il renvoie à une webographie externe.

**Problématique.** Comment construire, à partir de sources publiques et gratuites de
renseignement sur les menaces (*Cyber Threat Intelligence*, CTI), un système reproductible qui
collecte, structure, analyse et expose des données sur les cybermenaces pertinentes pour les
PME, sans exiger de compétence technique de l'utilisateur final ?

La réponse retenue est **data-driven** : plutôt qu'un rapport rédigé à la main à une date
donnée, une chaîne automatisée qui :
- se met à jour en continu ;
- permet de remonter chaque chiffre jusqu'à la donnée source ;
- calcule chaque métrique à un seul endroit ;
- alimente plusieurs canaux de diffusion (API, tableau de bord, PDF) à partir de la même base.

## 2. Objectifs

| Type | Objectif |
|---|---|
| Général | Concevoir un observatoire des cybermenaces visant les PME, de la collecte jusqu'à la restitution à des non-techniciens. |
| Données | Identifier des sources de CTI publiques, gratuites et documentées ; construire un schéma unifié aligné sur la taxonomie du guide. |
| Technique | 4 connecteurs Python ; orchestration quotidienne avec Airflow ; chargement idempotent dans PostgreSQL et Elasticsearch ; API Django REST ; dashboard React ; rapports PDF ReportLab. |
| Analytique | Statistiques descriptives fiables ; modèle de tendance interprétable et prudent, qui refuse de prévoir quand l'historique est insuffisant. |

## 3. Vue d'ensemble de l'architecture

```
┌──────────────────────── SOURCES CTI PUBLIQUES ────────────────────────┐
│  URLhaus (URL malveillantes)      MalwareBazaar (échantillons malware) │
│  NIST NVD (vulnérabilités CVE)    AlienVault OTX (pulses / campagnes)  │
└───────────────────────────────────┬───────────────────────────────────┘
                                    │  HTTP (requests, retries, limite de débit)
                                    ▼
┌─────────────────────────── EXTRACTION / TRANSFORMATION ───────────────┐
│  scrapers/*.py  ──►  taxonomy.py (classement)  ──►  models.Incident    │
└───────────────────────────────────┬───────────────────────────────────┘
                                    │  orchestré par Airflow (DAG quotidien 06:00 UTC)
                                    ▼
┌──────────────────────────────── CHARGEMENT ───────────────────────────┐
│  etl/load_postgres.py ──► PostgreSQL  (source de vérité, SQL)          │
│  etl/load_elastic.py  ──► Elasticsearch ──► Kibana (recherche libre)   │
└───────────────────────────────────┬───────────────────────────────────┘
                                    ▼
┌──────────────────────────────── ANALYSE ──────────────────────────────┐
│  analysis/stats.py (agrégations)   analysis/predict.py (prévision)     │
└──────────┬───────────────────────────┬────────────────────────┬───────┘
           ▼                           ▼                        ▼
   API Django REST            Dashboard React            Rapports PDF
   (api/incidents_api)        (api/dashboard)            (reports/)
```

**Principe directeur : une seule source de vérité.** Toute métrique est calculée par une
fonction de `analysis/`. L'API, le dashboard (via l'API) et le générateur PDF appellent ces
mêmes fonctions. Un chiffre affiché à l'écran est donc identique à celui du PDF, et changer
la définition d'une métrique se fait à un seul endroit.

### Technologies

| Technologie | Couche | Rôle |
|---|---|---|
| Python 3 + `requests` | Extraction | Interroger les 4 API publiques (retries, limite de débit). |
| `pandas` | Transformation / analyse | Agrégations et séries temporelles. |
| PostgreSQL 16 | Stockage | Source de vérité structurée, requêtes SQL, index d'idempotence. |
| Elasticsearch 8.14 + Kibana | Stockage / exploration | Recherche plein texte et exploration interactive. |
| Apache Airflow 2.9 | Orchestration | Planification quotidienne, tâches indépendantes, reprises sur erreur. |
| Docker Compose | Déploiement | Pile reproductible en une commande. |
| scikit-learn | Analyse prédictive | Régression linéaire interprétable. |
| Django + Django REST Framework | Exposition | API REST JSON. |
| React 18 + Recharts (CDN) | Visualisation | Tableau de bord en un seul fichier HTML. |
| ReportLab | Restitution | Génération des rapports PDF. |
| pytest + GitHub Actions | Qualité | Tests automatiques à chaque push. |

## 4. Démarche en trois jalons

Le stage a suivi une progression **explorer et collecter → industrialiser → valoriser** :

| Jalon | Question traitée | Livrables |
|---|---|---|
| 1 — Collecte | Quelles sources ? Quel schéma ? Les données sont-elles exploitables ? | Scrapers, taxonomie, schéma, `run_phase1.py`, fichiers CSV/JSON d'échantillon, catalogue des sources |
| 2 — ETL | Comment automatiser, stocker sans doublons et analyser ? | Docker Compose, schéma SQL, DAG Airflow, chargeurs idempotents, statistiques, prévision |
| 3 — Portail | Comment rendre tout cela utile à un non-technicien ? | API REST, dashboard, rapports PDF sectoriels |

Chaque jalon réutilise le code du précédent sans le réécrire : les scrapers du Jalon 1 sont
ceux qu'Airflow déclenche au Jalon 2, et les fonctions d'analyse du Jalon 2 sont celles
qu'exposent l'API et le PDF au Jalon 3.

## 5. Jalon 1 — Collecte et structuration

### 5.1 Les quatre sources

| Source | Données | Pourquoi elle a été retenue | Accès |
|---|---|---|---|
| **URLhaus** (abuse.ch) | URL malveillantes récentes (distribution de malware, phishing) | Couvre le phishing et la distribution de malware | API JSON + `Auth-Key` abuse.ch |
| **MalwareBazaar** (abuse.ch) | Échantillons de malware : famille, type de fichier, tags | Vue sur les binaires eux-mêmes, en complément des URL | API POST `get_recent` + `Auth-Key` |
| **NIST NVD** | Vulnérabilités publiées (CVE) avec score CVSS | Référence mondiale des failles que les PME doivent corriger | API REST 2.0, clé optionnelle |
| **AlienVault OTX** | « Pulses » : indicateurs regroupés par campagne | Contexte sur les campagnes en cours | API + clé `X-OTX-API-KEY` |

### 5.2 Architecture des scrapers (`scrapers/`)

Tous les scrapers héritent de `BaseScraper` (`scrapers/base.py`), qui fournit :
- une **session HTTP avec reprises automatiques** : 4 tentatives, attente exponentielle
  (facteur 1,5), sur les codes 429, 500, 502, 503 et 504 ;
- une **limite de débit** : un intervalle minimal entre deux requêtes (1 s par défaut ;
  pour NVD, 0,7 s avec clé et 6 s sans, conformément aux quotas de l'API) ;
- la **journalisation du corps des réponses d'erreur**, car abuse.ch et OTX y expliquent
  précisément le problème (clé invalide, mauvaise méthode…) ;
- une interface unique : `fetch(limit) -> list[Incident]`.

Chaque scraper concret ne fait que deux choses : interroger son API et **normaliser** chaque
enregistrement en `Incident` :

| Scraper | Indicateur | Sévérité | Particularités |
|---|---|---|---|
| `urlhaus.py` | l'URL | 3 si l'URL est encore en ligne, sinon 2 | Vecteur déduit du champ `threat` et des tags |
| `malwarebazaar.py` | hash SHA-256 | 3 | Vecteur par défaut `malware` si aucun mot-clé plus précis (ex. `ransom`) |
| `nvd.py` | identifiant CVE | Score CVSS converti en 0–4 | Toujours `vulnerability` / `strategique` ; CVSS v3.1 > v3.0 > v2 |
| `otx.py` | identifiant du pulse | 2 | `region = "Morocco"` si le Maroc fait partie des pays ciblés |

**Conversion CVSS → sévérité 0–4** (`nvd.cvss_to_severity`) :

| Score CVSS | Sévérité |
|---|---|
| ≥ 9,0 (critique) | 4 |
| 7,0 – 8,9 (élevé) | 3 |
| 4,0 – 6,9 (moyen) | 2 |
| 0,1 – 3,9 (faible) | 1 |
| 0 ou absent | 0 |

**Résilience.** Une source en panne ou sans clé ne bloque pas les autres : l'erreur est
journalisée et la collecte continue avec les flux restants.

### 5.3 La taxonomie (`taxonomy.py`)

`taxonomy.py` est l'unique référence du vocabulaire. Il traduit le guide CMRPI/AUSIM en
énumérations Python.

**Catégories (motif de l'attaquant)** :

| Catégorie | Motif |
|---|---|
| `ludique` | Opportuniste, faible sophistication |
| `cupide` | Financier : fraude, rançongiciel, extorsion |
| `terroriste` | Idéologique : destruction ou perturbation |
| `strategique` | Espionnage, intelligence économique, actions étatiques |
| `inconnu` | Pas encore classé |

**Vecteurs opérationnels** : les 10 du guide (`phishing`, `ransomware`, `malware`,
`spoofing`, `credential_stuffing`, `data_exfiltration`, `social_engineering`,
`mobile_risk`, `email_threat`, `supply_chain`), plus `vulnerability` pour les CVE et
`other` quand rien ne correspond.

Le fichier définit aussi une liste de **secteurs** (BFSI, commerce, industrie,
administration, tourisme, santé, éducation, télécoms/IT, agriculture, transport) et
l'**origine du risque** (externe / interne).

**Classement automatique par règles.** Les flux n'utilisent pas le vocabulaire du guide. Un
dictionnaire ordonné associe des mots-clés aux vecteurs, et la première correspondance
l'emporte :

| Mot-clé (sous-chaîne, insensible à la casse) | Vecteur |
|---|---|
| `ransom`, `locker` | ransomware |
| `phish` | phishing |
| `credential`, `stuffing` | credential_stuffing |
| `spoof` | spoofing |
| `exfil`, `leak` | data_exfiltration |
| `social`, `keylog` | social_engineering |
| `android`, `mobile`, `smish` | mobile_risk |
| `email`, `spam` | email_threat |
| `supply` | supply_chain |
| `trojan`, `botnet`, `loader`, `stealer`, `rat`, `worm`, `backdoor` | malware |
| `exploit`, `cve`, `vuln` | vulnerability |
| `malware` | malware |

L'ordre est voulu : un échantillon étiqueté à la fois « trojan » et « ransomware » est classé
`ransomware`, le vecteur le plus spécifique et le plus grave pour une PME.

La **catégorie découle du vecteur** : les vecteurs à motif financier (malware, phishing,
ransomware, credential stuffing, spoofing, exfiltration, ingénierie sociale, courriel,
mobile) → `cupide` ; `vulnerability` et `supply_chain` → `strategique` ; `other` → `inconnu`.

Pourquoi des règles plutôt qu'un modèle d'apprentissage ? Parce que chaque classement est
**traçable et vérifiable à la main**, une qualité indispensable tant que le projet est jeune
et qu'aucun jeu de données étiqueté n'existe pour entraîner un modèle.

### 5.4 Le schéma unifié (`models.py`)

Quelle que soit la source, chaque observation devient un `Incident` (dataclass Python) :

| Champ | Type | Description |
|---|---|---|
| `id` | UUID | Identifiant unique |
| `source` | texte | `urlhaus`, `malwarebazaar`, `cve_nvd`, `otx` |
| `date_observed` | date | Date d'observation ou de publication |
| `threat_category` | énumération | Motif (taxonomie) |
| `threat_vector` | énumération | Vecteur (taxonomie) |
| `severity` | entier 0–4 | Gravité |
| `indicator` | texte | L'IOC : URL, hash, CVE, identifiant de pulse |
| `description` | texte | Description lisible |
| `raw_payload` | JSON | Enregistrement brut d'origine (audit) |
| `sector`, `region`, `risk_origin` | — | Enrichissement (secteur, région, origine) |
| `ingested_at` | horodatage | Date d'ingestion |

`Incident.to_row()` produit une ligne plate (énumérations converties en texte, JSON
sérialisé), utilisée aussi bien pour le CSV que pour transmettre les données entre tâches
Airflow.

`SourceRecord` décrit une ligne du **catalogue des sources** : nom, type, URL, statut,
code HTTP, date du contrôle.

### 5.5 Audit des sources (`webography_audit.py`)

Ce script vérifie par HTTP (HEAD, puis GET si besoin) les 11 sources du catalogue :
- la webographie du guide ;
- les 4 flux ;
- 2 études de cas.

Il classe chacune en `active` ou `dead` et produit `sources_catalog.csv`. C'est la preuve que
les références du guide, datées, ont été évaluées de façon critique : plusieurs liens de la
webographie répondent 404.

### 5.6 L'orchestrateur du Jalon 1 (`run_phase1.py`)

Une seule commande, trois étapes :
1. audit des sources → `output/sources_catalog.csv` ;
2. collecte des 4 flux → `output/incidents.csv` et `output/incidents.json` ;
3. affichage d'une répartition par source, vecteur et catégorie pour contrôler le classement.

## 6. Jalon 2 — Pipeline ETL industrialisé

### 6.1 La pile Docker (`docker-compose.yml`)

| Service | Image | Port | Rôle |
|---|---|---|---|
| `postgres` | postgres:16 | 5432 | Base `observatoire` ; `sql/schema.sql` est exécuté au premier démarrage |
| `elasticsearch` | elasticsearch:8.14.0 | 9200 | Nœud unique, sécurité désactivée (développement) |
| `kibana` | kibana:8.14.0 | 5601 | Exploration des documents indexés |
| `airflow` | apache/airflow:2.9.2 | 8080 | Mode `standalone` : serveur web + ordonnanceur + utilisateur admin |

Des contrôles de santé (`healthcheck`) font démarrer Airflow et Kibana seulement quand
PostgreSQL et Elasticsearch sont prêts. Le code du projet (scrapers, taxonomie, modèles,
ETL) est monté dans le conteneur Airflow : le DAG utilise exactement le même code que les
scripts locaux. Les ports sont configurables (`PG_PORT`, `AIRFLOW_PORT`).

### 6.2 Le schéma SQL (`sql/schema.sql`)

La table `incidents` reprend les champs de `models.Incident`. Elle ajoute des contraintes :
sévérité comprise entre 0 et 4, `raw_payload` en `JSONB`, `ingested_at` par défaut à
`now()`.

```sql
CREATE UNIQUE INDEX IF NOT EXISTS uq_incident_source_indicator
    ON incidents (source, indicator) WHERE indicator IS NOT NULL;
```

Cet **index unique partiel** porte l'idempotence : un même indicateur venant de la même
source ne peut exister qu'une fois. Des index sur la date, le vecteur et le secteur
accélèrent les agrégations.

Deux tables sont prévues pour la suite :
- `sme_maturity_responses`, pour un questionnaire de maturité des PME ;
- `sources_catalog`.

### 6.3 Le DAG Airflow (`dags/observatoire_ingest_dag.py`)

```
extract_urlhaus        ──►  load_urlhaus
extract_malwarebazaar  ──►  load_malwarebazaar
extract_nvd            ──►  load_nvd
extract_otx            ──►  load_otx
```

| Paramètre | Valeur | Raison |
|---|---|---|
| `dag_id` | `observatoire_ingest` | — |
| Planification | `0 6 * * *` (tous les jours à 06:00 UTC) | Les flux évoluent à l'échelle de la journée |
| `retries` / `retry_delay` | 2 tentatives, espacées de 5 min | Absorber les pannes passagères des API |
| `catchup` | `False` | Ne pas rejouer les jours passés au démarrage |
| Fenêtre NVD | 2 derniers jours | Exécution quotidienne avec recouvrement, sans trou |
| Limite par flux | 500 enregistrements | — |

**Une paire de tâches par source (8 tâches) plutôt qu'une seule grosse tâche** : si OTX tombe,
URLhaus, MalwareBazaar et NVD sont quand même ingérés, et Airflow ne réessaie que la tâche
en échec.

Les tâches `extract_*` poussent les incidents dans XCom sous forme de dictionnaires (JSON).
Les tâches `load_*` les reconstruisent en `Incident`, puis appellent les deux chargeurs.

### 6.4 Chargement idempotent (`etl/`)

**Idempotent** : exécuter deux fois le chargement sur les mêmes données produit le même état
qu'une seule exécution, sans doublon ni corruption. C'est ce qui permet de relancer le DAG
ou de rattraper une exécution sans comptabilité manuelle.

- **PostgreSQL** (`load_postgres.py`) : insertion groupée (`execute_values`) avec
  `ON CONFLICT (source, indicator) WHERE indicator IS NOT NULL DO NOTHING`. Le chargeur
  compte les lignes avant et après pour indiquer combien sont nouvelles et combien de
  doublons ont été ignorés.
- **Elasticsearch** (`load_elastic.py`) : indexation groupée (`helpers.bulk`) dans l'index
  `incidents`, avec un mapping explicite (`keyword` pour les champs de filtre, `date`,
  `integer`, `text` pour la description). L'`_id` du document vaut
  `sha1(source + "|" + indicator)`, la même clé que l'index unique PostgreSQL : réindexer un
  incident déjà vu écrase le document au lieu de le dupliquer.

### 6.5 Exécution locale (`run_etl_local.py`)

Ce script enchaîne la même chaîne que le DAG (4 scrapers → PostgreSQL → Elasticsearch), sans
Airflow. Il sert aux démonstrations et au débogage.

## 7. Analyse statistique et modèle prédictif

### 7.1 Statistiques descriptives (`analysis/stats.py`)

Chaque fonction exécute une requête SQL et renvoie un `DataFrame` pandas. Le même résultat
sert ensuite à la ligne de commande, à l'API (`to_dict()`) et au PDF (tableaux).

| Fonction | Résultat |
|---|---|
| `by_vector()` | Nombre et pourcentage d'incidents par vecteur (fonction de fenêtre `SUM() OVER ()`) |
| `by_category()` | Nombre par catégorie |
| `daily_counts(vector=None)` | Série `ds` (date) / `y` (nombre), éventuellement pour un seul vecteur |
| `severity_profile()` | Nombre par couple (vecteur, sévérité) |
| `weekly_summary()` | Volumes par semaine (`date_trunc('week', …)`) et par vecteur |

### 7.2 Modèle de tendance (`analysis/predict.py`)

**Variables explicatives**, construites à partir de la date :
- `t` : nombre de jours écoulés depuis le premier jour de l'historique (la tendance) ;
- `dow_0 … dow_6` : jour de la semaine en *one-hot* (la composante hebdomadaire).

**Modèle** : `LinearRegression` de scikit-learn, avec une variante de Poisson
(`PoissonRegressor`) disponible en option. En simplifiant :

```
y(jour) ≈ a · t + b_jour_de_la_semaine
```

- **Tendance hebdomadaire** = `a × 7`, soit le nombre d'incidents gagnés ou perdus par
  semaine. C'est le chiffre affiché dans le dashboard et le PDF.
- **Prévision** : le modèle est appliqué aux 14 jours suivants. Les valeurs négatives sont
  ramenées à 0, puisqu'un nombre d'incidents ne peut pas être négatif.
- **Erreur** : MAE (erreur absolue moyenne) calculée sur l'historique d'entraînement.

**Garde-fou des 14 jours.** Si une série compte moins de 14 jours de données, soit deux cycles
hebdomadaires complets, le modèle refuse de prévoir et renvoie :

```json
{"status": "insufficient_data", "message": "Only 9 days of history — need >= 14. ...", "n_days": 9}
```

**Pourquoi un modèle aussi simple ?** Un rapport destiné à des dirigeants de PME doit pouvoir
justifier chaque chiffre. Une régression linéaire s'explique en une phrase (« +X incidents par
semaine, avec un creux le week-end »). Des modèles plus complexes (ARIMA, Prophet, réseaux de
neurones) n'ont de sens qu'avec plusieurs mois d'historique.

## 8. Jalon 3 — Portail : API, dashboard, rapports

### 8.1 API Django REST (`api/`)

- **Projet** `observatoire_api` : la configuration lit la même variable `OBS_PG_DSN` que
  l'ETL ; pagination `LimitOffset` de 50 éléments ; CORS ouvert en développement ; rendu
  JSON et interface navigable de DRF.
- **Application** `incidents_api` : modèle Django **non géré** (`managed = False`). La table
  appartient à `sql/schema.sql` et à l'ETL ; Django ne fait que lire, ce qui évite deux
  systèmes de migration concurrents sur la même table.

| Endpoint | Méthode | Rôle |
|---|---|---|
| `/api/summary/` | GET | KPI : total, vecteur dominant et sa part, tendance hebdomadaire, jours d'historique |
| `/api/incidents/` | GET | Liste paginée ; filtres `source`, `threat_vector`, `threat_category`, `sector`, `severity` ; `search` (description, indicateur) ; `ordering` |
| `/api/stats/by_vector/` | GET | `stats.by_vector()` |
| `/api/stats/by_category/` | GET | `stats.by_category()` |
| `/api/stats/daily/` | GET | `stats.daily_counts()` (paramètre optionnel `?vector=`) |
| `/api/stats/severity/` | GET | `stats.severity_profile()` |
| `/api/stats/weekly/` | GET | `stats.weekly_summary()` |
| `/api/predict/` | GET | `predict.fit_and_forecast()` (paramètres `?vector=`, `?horizon=`) |

Deux points d'entrée supplémentaires alimentent les boutons du dashboard :
- `/api/export/csv/` : incidents filtrés, colonnes essentielles ;
- `/api/export/pdf/` : rapport généré à la demande avec le même générateur que la ligne de
  commande.

**Choix d'expérience utilisateur.** `/api/predict/` répond toujours HTTP 200. Un historique
insuffisant n'est pas une panne : le dashboard affiche « Données insuffisantes » plutôt
qu'un message d'erreur qu'un utilisateur non technique prendrait pour un dysfonctionnement.

### 8.2 Tableau de bord React (`api/dashboard/index.html`)

Un **seul fichier HTML** charge React 18, Recharts et Babel depuis un CDN, avec des versions
fixées. Il n'y a donc ni `npm` ni chaîne de compilation : le fichier s'ouvre avec un simple
serveur statique et se modifie dans n'importe quel éditeur.

| Zone | Contenu | Endpoint |
|---|---|---|
| Bandeau KPI | Incidents totaux, vecteur dominant, tendance, statut du pipeline | `/api/summary/` |
| Barres | Répartition par vecteur | `/api/stats/by_vector/` |
| Camembert | Répartition par catégorie | `/api/stats/by_category/` |
| Courbe | Volumes journaliers, avec sélecteur de vecteur | `/api/stats/daily/` |
| Courbe pointillée | Prévision à 14 jours, avec sélecteur ; message dédié si l'historique est insuffisant | `/api/predict/` |
| Tableau | 10 derniers incidents | `/api/incidents/?limit=10&ordering=-date_observed` |
| Boutons | Télécharger CSV / PDF | `/api/export/*` |

### 8.3 Rapports sectoriels PDF (`reports/generate_report.py`)

```bash
python reports/generate_report.py                  # rapport agrégé
python reports/generate_report.py --sector bfsi    # rapport ciblé sur un secteur
```

Structure du document (ReportLab, A4) :

| Section | Contenu |
|---|---|
| Couverture | Titre, portée (agrégat ou secteur), période, référence CMRPI/EMC |
| 1. Résumé exécutif | Total, vecteur dominant et sa part, tendance |
| 2. Répartition par vecteur | Tableau + commentaire sur la prédominance des menaces techniques |
| 3. Répartition par catégorie | Tableau + commentaire sur les motifs absents des flux |
| 4. Profil de sévérité | Distribution des niveaux 0–4 par vecteur |
| 5. Prévisions à 14 jours | Historique, MAE, tendance et projection quotidienne, ou message si l'historique est insuffisant |
| 6. Recommandations aux PME | 4 recommandations : sensibilisation au phishing, sauvegardes hors ligne testées, correctifs sous 15 jours pour les CVE de score CVSS ≥ 7, questionnaire de maturité |

Le PDF est écrit dans `reports/output/`. Un exemple se trouve dans
[`docs/exemple_rapport_bfsi.pdf`](exemple_rapport_bfsi.pdf).

## 9. Parcours complet d'une donnée

Exemple : une URL de distribution de malware signalée sur URLhaus.

1. **Extraction.** Chaque jour à 06:00 UTC, la tâche `extract_urlhaus` appelle
   `URLhausScraper.fetch()`. L'API renvoie un enregistrement comme :
   `{"url": "hxxp://203[.]0[.]113[.]5:37303/i", "url_status": "online", "threat": "malware_download", "tags": ["elf", "mozi"], "date_added": "2026-07-08 …"}`
   (exemple défangé).
2. **Transformation.** `classify_vector("malware_download", "elf mozi")` trouve `malware`,
   d'où la catégorie `cupide`. Comme l'URL est en ligne, la sévérité vaut 3. Le scraper
   construit un `Incident` et `to_row()` l'aplatit pour XCom.
3. **Chargement.** `load_urlhaus` insère la ligne dans PostgreSQL (rien ne se passe si
   `(urlhaus, URL)` existe déjà) et l'indexe dans Elasticsearch sous
   `_id = sha1("urlhaus|URL")`.
4. **Analyse.** L'incident est compté dans `by_vector()` (malware), `by_category()` (cupide),
   `severity_profile()` (malware, 3) et dans la série journalière qui nourrit la prévision.
5. **Restitution.** Il apparaît dans les barres et la courbe du dashboard, dans le tableau
   des incidents récents, dans `/api/incidents/` et dans les tableaux du PDF.

## 10. Jeu d'exemple et défangage

`data/sample_incidents.csv.gz` contient **2 660 incidents réels** collectés par le pipeline
entre mai et juillet 2026. Ce jeu permet de tester le dashboard, l'API, les rapports et la
prévision (qui exige au moins 14 jours d'historique) sans attendre des semaines de collecte :

```bash
python load_sample.py --elastic
```

Le chargement réutilise les chargeurs ETL : il est donc idempotent lui aussi.

**Défangage.** Le dépôt étant public, les indicateurs sont neutralisés par
`tools/defang.py` pour qu'aucun lien ne soit cliquable ni résolu par erreur :
- `http` → `hxxp`, `https` → `hxxps` ;
- `.` → `[.]` dans les noms d'hôte, les domaines et les adresses IP ;
- le champ `raw_payload` (pseudonymes des personnes qui signalent, liens, commentaires) est
  retiré des exemples.

Les indicateurs d'exemple sont défangés et viennent de flux publics (URLhaus, MalwareBazaar,
NVD, OTX).

`data/phase1_sample/` contient une sortie d'exemple de `run_phase1.py`, défangée de la même
manière.

## 11. Tests et intégration continue

```bash
pytest -q       # 17 tests, sans base de données ni réseau
```

| Fichier | Ce qui est vérifié |
|---|---|
| `test_taxonomy.py` | Détection des mots-clés, priorité de la première règle, insensibilité à la casse, cas `other`, correspondance vecteur → catégorie |
| `test_scrapers.py` | Bornes du mapping CVSS → 0–4, préférence CVSS v3.1, normalisation URLhaus (date, vecteur, sévérité), `to_row()` sérialisable, `_id` Elasticsearch stable entre deux collectes |
| `test_predict.py` | Refus sous 14 jours ; prévision de 14 valeurs positives ; tendance retrouvée sur une série synthétique (pente de 2/jour → +14/semaine) |
| `test_defang.py` | URL, domaines et IP défangés ; idempotence ; texte ordinaire inchangé |
| `test_sample.py` | 2 660 incidents, ≥ 14 jours, aucun doublon `(source, indicator)`, 4 sources, sévérités entre 0 et 4 |

**CI GitHub Actions** (`.github/workflows/tests.yml`) : à chaque push et à chaque pull request,
installation des dépendances (Python 3.11), `pytest -q` et `python manage.py check` pour
Django.

Validation manuelle complémentaire de la pile complète :
- les 8 tâches Airflow sont en succès ;
- les endpoints répondent 200 ;
- le dashboard est rendu dans un navigateur ;
- le PDF contient bien ses 6 sections.

## 12. Installation et exécution pas à pas

**Prérequis** : Python 3.10+, Docker Desktop, et des clés gratuites abuse.ch et OTX (NVD est
optionnel).

```bash
# 1. Dépendances et configuration
pip install -r requirements.txt
cp .env.example .env                 # renseigner ABUSE_CH_AUTH_KEY, NVD_API_KEY, OTX_API_KEY

# 2. Jalon 1 seul (sans Docker)
python run_phase1.py                 # -> output/incidents.csv, incidents.json, sources_catalog.csv

# 3. Pile de stockage et d'orchestration
docker compose up -d
docker compose ps                    # postgres et elasticsearch doivent être "healthy"

# 4. Données
python load_sample.py --elastic      # jeu d'exemple
python run_etl_local.py              # et/ou collecte en direct

# 5. Airflow : http://localhost:8080  (utilisateur admin)
docker compose exec airflow cat /opt/airflow/standalone_admin_password.txt
#    -> activer puis déclencher le DAG observatoire_ingest

# 6. Kibana : http://localhost:5601  (index "incidents")

# 7. API puis dashboard
cd api && python manage.py runserver 8000              # http://localhost:8000/api/summary/
cd api/dashboard && python -m http.server 8001         # http://localhost:8001

# 8. Rapports
python reports/generate_report.py --sector bfsi --out reports/output/rapport_bfsi.pdf

# 9. Tests
pytest -q
```

| Variable `.env` | Rôle | Valeur par défaut |
|---|---|---|
| `ABUSE_CH_AUTH_KEY` | URLhaus + MalwareBazaar | — |
| `NVD_API_KEY` | NVD (débit relevé) | — |
| `OTX_API_KEY` | AlienVault OTX | — |
| `OBS_PG_DSN` | Connexion PostgreSQL | `postgresql://observatoire:observatoire@localhost:5432/observatoire` |
| `OBS_ES_URL` | Connexion Elasticsearch | `http://localhost:9200` |
| `PG_PORT`, `AIRFLOW_PORT` | Ports exposés par Docker | `5432`, `8080` |

## 13. Résultats mesurés sur le jeu d'exemple

Tous les chiffres de cette section proviennent de `data/sample_incidents.csv.gz` : 2 660
incidents, du 5 mai au 14 juillet 2026, sur 27 jours distincts.

**Par source**

| Source | Incidents |
|---|---|
| NIST NVD | 1 473 |
| URLhaus | 1 009 |
| MalwareBazaar | 90 |
| AlienVault OTX | 88 |

**Par vecteur**

| Vecteur | Incidents | % |
|---|---|---|
| vulnerability | 1 474 | 55,4 |
| malware | 1 106 | 41,6 |
| phishing | 35 | 1,3 |
| credential_stuffing | 15 | 0,6 |
| ransomware | 12 | 0,5 |
| social_engineering | 7 | 0,3 |
| data_exfiltration | 4 | 0,2 |
| mobile_risk | 2 | 0,1 |
| supply_chain | 2 | 0,1 |
| email_threat | 2 | 0,1 |
| spoofing | 1 | < 0,1 |

**Par catégorie** : stratégique 1 476 (55,5 %), cupide 1 184 (44,5 %), ludique 0,
terroriste 0.

**Par sévérité** : 0 : 212 ; 1 : 50 ; 2 : 1 080 ; 3 : 1 191 ; 4 : 127.

**Idempotence** : premier chargement, 2 660 lignes insérées ; second chargement immédiat,
0 ligne insérée et 2 660 doublons ignorés. Elasticsearch contient 2 660 documents, autant
que PostgreSQL.

**Prévisions**

| Série | Jours d'historique | Résultat |
|---|---|---|
| Agrégat | 27 | +40,04 incidents/semaine, MAE 105,68 |
| phishing | 20 | +0,20 incident/semaine, MAE 0,65 |
| credential_stuffing | 13 | refusée |
| malware | 10 | refusée |
| vulnerability | 9 | refusée |
| ransomware | 9 | refusée |

**Lecture des résultats**

- La domination de `vulnerability` et `malware` reflète la nature des sources : NVD ne
  publie que des CVE, et URLhaus et MalwareBazaar que des indicateurs de malware. Ce n'est
  pas une mesure de la fréquence réelle des attaques contre les PME.
- Les catégories `ludique` et `terroriste` sont absentes parce qu'aucune des quatre sources
  ne produit d'indicateurs de ces motifs.
- Sur l'agrégat, la MAE est élevée par rapport à la tendance : les volumes journaliers sont
  très irréguliers. La tendance est un ordre de grandeur. Pour `phishing`, signal faible mais
  régulier, l'erreur moyenne reste inférieure à un incident par jour.
- Quatre vecteurs n'ont pas de prévision : c'est le garde-fou des 14 jours qui fonctionne
  comme prévu, pas une défaillance.

## 14. Sécurité et bonnes pratiques

- **Secrets** : les clés API ne vivent que dans `.env`, exclu par `.gitignore` ; seul
  `.env.example` (valeurs vides) est versionné. Le code lit les clés par `os.getenv`.
- **Contrôles avant publication** : historique vérifié avec gitleaks (aucune fuite) et
  recherche des valeurs réelles des clés (aucune occurrence).
- **Données publiques** : indicateurs défangés, données brutes retirées des exemples.
- **Accès à la base** : Django lit la table sans la gérer ; seul l'ETL écrit.
- **Configuration de développement** (à durcir avant toute mise en production) : sécurité
  Elasticsearch désactivée, CORS ouvert, `DEBUG` Django activé, clé secrète Django par
  défaut, Airflow en mode `standalone`.

## 15. Améliorations après le stage

Ces évolutions ont été faites en décembre 2026, après le stage :

| Amélioration | Détail |
|---|---|
| Doublons Elasticsearch | L'`_id` était l'UUID de l'incident, régénéré à chaque collecte : PostgreSQL ignorait les incidents déjà vus mais Elasticsearch les dupliquait. L'`_id` est désormais dérivé de `(source, indicator)`. |
| URLhaus | abuse.ch a retiré l'export CSV sans clé le 21 octobre 2026 (HTTP 410). Le scraper utilise l'API JSON avec `Auth-Key`. |
| Dashboard | Versions CDN fixées (`@babel/standalone` 7, sinon la v8 casse la page) ; `prop-types` chargé avant Recharts ; animations désactivées pour un rendu immédiat. |
| Tests et CI | 17 tests pytest et un workflow GitHub Actions. |
| Jeu d'exemple | Défangage (`tools/defang.py`), retrait de `raw_payload`, chargement en une commande (`load_sample.py`). |
| Docker | Ports configurables ; en local, Airflow sur le port 8081. |
| Robustesse | Avertissement pandas filtré ; sortie console compatible Windows ; signe de la tendance correctement affiché dans le PDF. |
| Organisation | Dépôt unique regroupant les trois jalons. |

## 16. Limites

- **Représentativité** : les flux sont internationaux et généralistes, et ne proviennent pas
  de capteurs déployés au Maroc. La répartition observée décrit les flux, pas l'exposition
  réelle des PME marocaines.
- **Secteur** : le champ `sector` vaut `unknown` pour les données collectées ; `--sector`
  change la portée affichée dans le rapport, mais le vrai filtrage sectoriel attend des données
  de PME.
- **Historique court** : beaucoup de vecteurs restent sous le seuil des 14 jours.
- **Modèle simple** : il ne capte ni les effets non linéaires ni les saisonnalités longues ;
  la MAE est mesurée sur les données d'entraînement.
- **Classement par mots-clés** : explicable mais sensible au vocabulaire des flux (par
  exemple, la sous-chaîne `rat` peut apparaître dans d'autres mots).
- **Indicateur « Statut du pipeline »** du dashboard : texte fixe, non relié à l'état réel
  d'Airflow.

## 17. Perspectives

Pistes **non implémentées** :

- intégrer des sources locales ou régionales, et le questionnaire de maturité des PME (table
  `sme_maturity_responses` déjà prévue) pour un vrai ciblage sectoriel ;
- enrichir les données (géographie, secteur de la cible) ;
- adopter des modèles prédictifs plus avancés une fois plusieurs mois d'historique accumulés,
  avec une validation sur des données de test ;
- améliorer le classement (correspondance sur mots entiers, puis apprentissage supervisé) ;
- ajouter l'authentification, une limitation de débit et un contrôle d'accès sur l'API ;
- relier le statut du pipeline à l'API Airflow ; ajouter une supervision et des alertes ;
- passer à un déploiement cloud et à une livraison continue.

## 18. Glossaire

| Terme | Définition |
|---|---|
| CTI | *Cyber Threat Intelligence* : renseignement sur les cybermenaces |
| IOC | Indicateur de compromission : URL, hash, IP, domaine… |
| CVE / CVSS | Identifiant public d'une vulnérabilité / score de gravité de 0 à 10 |
| ETL | *Extract, Transform, Load* : extraire, transformer, charger |
| DAG | Graphe orienté acyclique de tâches (Airflow) |
| XCom | Mécanisme d'échange de petites données entre tâches Airflow |
| Idempotence | Rejouer une opération ne change pas le résultat |
| MAE | Erreur absolue moyenne |
| Défangage | Neutraliser un indicateur (`hxxp`, `[.]`) pour qu'il ne soit pas cliquable |
| KPI | Indicateur clé de performance |
| BFSI | Banque, services financiers et assurance |

---

Auteure : **Marwa Hanini** — [GitHub @HANINIMarwa](https://github.com/HANINIMarwa) ·
[LinkedIn](https://www.linkedin.com/in/marwa-hanini-9421663b5)
