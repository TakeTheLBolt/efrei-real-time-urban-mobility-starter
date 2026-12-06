# Real-Time Urban Mobility Intelligence

Projet individuel EFREI M2 DE2, Integration et deploiement continus.

Plateforme qui collecte les trottinettes et velos en libre-service Dott a Paris, les enrichit avec la meteo,
les stocke (PostgreSQL et Cassandra), les expose via une API REST et un dashboard interactif, avec une chaine
CI/CD complete (Jenkins, SonarQube, Docker Hub, Kubernetes) et une supervision Prometheus/Grafana.

Depot : fork personnel, branche de travail `dev`.

## Sommaire

1. [Architecture](#1-architecture)
2. [Choix technologiques et organisation du depot](#2-choix-technologiques-et-organisation-du-depot)
3. [Donnees et regles metier](#3-donnees-et-regles-metier)
4. [Installation et lancement des composants](#4-installation-et-lancement-des-composants)
5. [Tests, couverture et Quality Gate](#5-tests-couverture-et-quality-gate)
6. [Pipeline Jenkins et credentials](#6-pipeline-jenkins-et-credentials)
7. [Docker Hub, Kubernetes et deploiement](#7-docker-hub-kubernetes-et-deploiement)
8. [Cassandra : configuration, replication et coherence](#8-cassandra-configuration-replication-et-coherence)
9. [Monitoring Prometheus et Grafana](#9-monitoring-prometheus-et-grafana)
10. [API](#10-api)
11. [Securite](#11-securite)
12. [Remise du projet](#12-remise-du-projet)

## 1. Architecture

```
Dott GBFS + Open-Meteo
        |  (toutes les 5 minutes)
   data_pipeline (Python, Pandas)
     |-- PostgreSQL : etat courant (1 ligne par vehicule), meteo, journal des ingestions
     '-- Cassandra (3 noeuds, RF=3) : historique des snapshots
        |
   backend (FastAPI)  --->  frontend (Streamlit)
        |
   /metrics ---> Prometheus ---> Grafana

Git push (dev) ---> Jenkins ---> tests ---> SonarQube (Quality Gate) ---> images Docker ---> Docker Hub ---> Kubernetes
```

Execution : Jenkins, SonarQube et le cluster Kubernetes (Minikube, driver Docker) tournent dans Docker Desktop.

Flux de donnees :

1. Le pipeline telecharge `free_bike_status` (Dott) et la meteo (Open-Meteo), nettoie et normalise.
2. Il ecrit l'etat courant dans PostgreSQL (upsert, purge des vehicules disparus) et le snapshot dans Cassandra.
3. L'API lit PostgreSQL (etat courant, filtres) et Cassandra (historique).
4. Le dashboard n'interroge que l'API.

Role de chaque stockage :

| Base | Role | Pourquoi |
|---|---|---|
| PostgreSQL | etat courant, meteo, derniere ingestion | filtres et agregations relationnels sur la derniere photo de la flotte |
| Cassandra | historique des snapshots | ecritures rapides en continu, lecture par periode, replication RF=3 |

La synchronisation est explicite : a chaque ingestion le pipeline ecrit dans les deux bases (pas de replication
native PostgreSQL vers Cassandra).

## 2. Choix technologiques et organisation du depot

| Besoin | Choix |
|---|---|
| Collecte et ETL | Python, Pandas, clients du starter (`requests`) |
| API | FastAPI, `prometheus-fastapi-instrumentator` |
| Dashboard | Streamlit, Plotly, Folium |
| Stockage | PostgreSQL 16, Cassandra 4.1 |
| CI/CD | Jenkins (config as code), SonarQube, pytest-cov |
| Conteneurs | Docker, Docker Hub |
| Orchestration | Kubernetes (Minikube, driver Docker) |
| Supervision | Prometheus, Grafana |

```
starter/          clients API Dott et Open-Meteo (fournis, reutilises par le pipeline)
data_pipeline/    collecte, nettoyage, normalisation, chargement dans les deux bases
database/         schemas PostgreSQL (.sql) et Cassandra (.cql)
backend/          API REST FastAPI
frontend/         dashboard Streamlit (app.py) et fonctions testables (helpers.py)
tests/            tests automatises (pytest)
k8s/              manifests Kubernetes (namespace, PostgreSQL, Cassandra, applications)
jenkins/          image Jenkins preconfiguree (Dockerfile, plugins, casc.yaml)
sonar/            configuration automatique de SonarQube
ci/               script d'acces de Jenkins au cluster
monitoring/       Prometheus/Grafana (values Helm, dashboard JSON)
scripts/          scenarios de coherence Cassandra
docs/             documentation detaillee et resultats des tests Cassandra
Jenkinsfile       pipeline CI/CD
docker-compose.yml           lancement local de l'application
docker-compose.jenkins.yml   Jenkins et SonarQube
```

## 3. Donnees et regles metier

- Sources : Dott GBFS Paris (`free_bike_status`) et Open-Meteo (temperature, humidite, precipitations, vent).
- Le flux public ne liste que les vehicules libres : les compteurs desactives et reserves sont donc proches de 0.
- Normalisation : batterie `current_fuel_percent * 100` (%), autonomie `current_range_meters / 1000` (km).
- Rejets : identifiant absent, doublon (la derniere remontee est conservee), coordonnees invalides ou hors Paris,
  batterie absente ou hors 0 a 100.
- **Disponible** = ni desactive, ni reserve. C'est une estimation simplifiee, pas une garantie de disponibilite commerciale.
- Niveaux de batterie : critique (< 20 %, rouge), faible (20 a < 40 %, orange), correct (>= 40 %, vert).
- Erreurs reseau : trois tentatives par source, une ingestion en echec est journalisee et la boucle continue.

Detail : [data_pipeline/README.md](data_pipeline/README.md) et [database/README.md](database/README.md).

## 4. Installation et lancement des composants

### 4.1 Application seule (Docker Compose)

Prerequis : Docker Desktop.

```bash
export POSTGRES_PASSWORD=<choisir>
docker compose up -d --build
# Dashboard http://localhost:8501   API http://localhost:8000/docs
```

### 4.2 Developpement Python

Prerequis : Python 3.11 recommande.

```bash
python -m venv .venv && source .venv/bin/activate        # Windows : .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
pytest --cov
```

### 4.3 Variables d'environnement

Modele dans `.env.example`. Le fichier `.env` reel n'est jamais versionne.

| Variable | Usage |
|---|---|
| `POSTGRES_HOST`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | acces PostgreSQL |
| `CASSANDRA_HOSTS`, `CASSANDRA_PORT` | noeuds Cassandra (separes par des virgules) |
| `INGEST_INTERVAL_SECONDS` | periode d'ingestion (300 par defaut) |
| `API_URL` | adresse de l'API pour le dashboard |
| `JENKINS_ADMIN_PASSWORD`, `SONAR_ADMIN_PASSWORD` | comptes admin Jenkins et SonarQube |
| `DOCKERHUB_USER`, `DOCKERHUB_TOKEN` | publication des images |
| `REPO_URL` | depot clone par Jenkins |
| `SONAR_TOKEN`, `KUBECONFIG_B64` | ajoutes par `sonar/setup.py` et `ci/minikube-kubeconfig.sh` |

### 4.4 Chaine CI/CD complete en local

```bash
minikube start --driver=docker --cpus=4 --memory=8192            # 1. cluster Kubernetes dans Docker
cp .env.example .env                                              # 2. renseigner les valeurs
docker compose -f docker-compose.jenkins.yml up -d sonarqube
python sonar/setup.py                                             # 3. mot de passe, token, Quality Gate
sh ci/minikube-kubeconfig.sh                                      # 4. acces de Jenkins au cluster
docker compose -f docker-compose.jenkins.yml -f docker-compose.jenkins.minikube.yml up -d --build
# Jenkins http://localhost:8080 (admin)   SonarQube http://localhost:9000
```

Le job `urban-mobility` (branche `dev`) est cree automatiquement. Lancer un build depuis Jenkins.

## 5. Tests, couverture et Quality Gate

```bash
pytest --cov --cov-report=xml
```

| Fichier | Couvre |
|---|---|
| `tests/test_transform.py` | transformations ETL, regles metier (batterie, disponibilite), rejets, doublons |
| `tests/test_pipeline.py` | ingestion de bout en bout avec bases simulees, nouvelles tentatives, schemas |
| `tests/test_backend.py` | endpoints API, filtres, validation, erreurs 503/404/422, metriques |
| `tests/test_frontend_helpers.py` | couleurs, statuts, formats du dashboard |
| `tests/test_dott_api.py`, `test_weather_api.py` | clients API du starter |

- 42 tests, couverture locale d'environ 93 % (seuil exige : 80 %).
- Perimetre exclu de la couverture (`.coveragerc`, `sonar-project.properties`) : `starter/main.py` (demo du starter),
  `frontend/app.py` (assemblage Streamlit, la logique testable est dans `frontend/helpers.py`), `tests/`, `ci/`, `jenkins/`, `sonar/`.
- Quality Gate `mobility-gate` (cree par `sonar/setup.py`) : couverture >= 80 %, duplication < 3 %, 0 bug, 0 vulnerabilite.
  Le pipeline s'arrete si le gate est rouge.
- Les rapports sont lisibles dans SonarQube (`http://localhost:9000`, projet `urban-mobility`) et la couverture correspond
  au commit analyse par le pipeline.

## 6. Pipeline Jenkins et credentials

Etapes du `Jenkinsfile` :

| Etape | Action |
|---|---|
| Checkout | clone le fork, branche `dev` |
| Preparation | Python 3.11 (uv), dependances de `requirements-dev.txt` |
| Tests | pytest avec couverture et rapport JUnit |
| Analyse qualite | sonar-scanner, attend le Quality Gate et echoue s'il est rouge |
| Build Docker | construit `um-backend`, `um-data_pipeline`, `um-frontend` |
| Publication | pousse les images sur Docker Hub (sans token : charge dans Minikube) |
| Deploiement | applique les manifests Kubernetes avec le tag du commit |
| Verification | rollout des StatefulSet et Deployments, health check de l'API |

Credentials Jenkins (crees par `jenkins/casc.yaml` a partir de `.env`, aucune valeur dans le depot) :

| ID | Type | Usage |
|---|---|---|
| `dockerhub-creds` | utilisateur/mot de passe | publication des images |
| `sonar-token` | secret text | analyse SonarQube |
| `postgres-password` | secret text | devient le Secret Kubernetes |
| `kubeconfig` | secret file | acces au cluster |

## 7. Docker Hub, Kubernetes et deploiement

Images (Dockerfile a la racine de chaque composant, construits depuis la racine du depot) :

| Image | Dockerfile |
|---|---|
| `<DOCKERHUB_USER>/um-backend` | `backend/Dockerfile` |
| `<DOCKERHUB_USER>/um-data_pipeline` | `data_pipeline/Dockerfile` |
| `<DOCKERHUB_USER>/um-frontend` | `frontend/Dockerfile` |

Tags : les 8 premiers caracteres du commit (`:<sha8>`), et `:latest`. Chaque version deployee est reliee a son commit.
Liens : `https://hub.docker.com/r/<DOCKERHUB_USER>/um-backend` (idem pour les deux autres).

Manifests (`k8s/`) : namespace `mobility`, PostgreSQL (StatefulSet, PVC), Cassandra (StatefulSet de 3 pods),
backend (2 replicas), pipeline, frontend. ConfigMap pour la configuration, Secret `mobility-secrets` pour le mot de passe
PostgreSQL (jamais versionne), probes de disponibilite et de vivacite, requests/limits, volumes persistants.

Deploiement manuel :

```bash
kubectl apply -f k8s/namespace.yaml
kubectl -n mobility create secret generic mobility-secrets --from-literal=POSTGRES_PASSWORD='<a choisir>'
kubectl apply -f k8s/postgres.yaml -f k8s/cassandra.yaml
export DOCKERHUB_USER=<compte> IMAGE_TAG=<sha8>
envsubst < k8s/apps.yaml | kubectl apply -f -
kubectl -n mobility get pods,svc,pvc,endpoints
kubectl -n mobility port-forward svc/frontend 8501:8501      # http://localhost:8501
```

Mise a jour : pousser sur `dev` (Jenkins reconstruit et redeploie) ou relancer `envsubst` avec un nouveau `IMAGE_TAG`.

Retour a une version precedente :

```bash
kubectl -n mobility rollout undo deployment/backend           # idem frontend, pipeline
# ou redeployer un tag precis
export IMAGE_TAG=<ancien sha8>; envsubst < k8s/apps.yaml | kubectl apply -f -
```

## 8. Cassandra : configuration, replication et coherence

- Keyspace `mobility` : `NetworkTopologyStrategy`, `datacenter1: 3` (RF=3), voir `database/cassandra_schema.cql`.
- StatefulSet de 3 pods (`cassandra-0..2`), service headless `cassandra`, un PVC de 5 Gi par pod, seeds `cassandra-0` et `cassandra-1`.
- Verification de la topologie : `kubectl -n mobility exec cassandra-0 -- nodetool status` (3 noeuds `UN`).
- **RF** (facteur de replication) : nombre de copies de chaque donnee dans le cluster (ici 3).
  **CL** (niveau de coherence) : nombre de replicas qui doivent repondre a une operation (ONE = 1, QUORUM = 2, ALL = 3).
  Le RF est un choix de stockage, le CL un choix par requete.
- Protocole des 5 scenarios (cluster sain, un noeud arrete, retour du noeud, deux noeuds arretes, coherence) et resultats :
  [docs/cassandra-tests.md](docs/cassandra-tests.md). Les commandes sont dans `scripts/cassandra_consistency.sh`.

## 9. Monitoring Prometheus et Grafana

Prometheus collecte l'API (`/metrics`) et les metriques du cluster (kube-state-metrics, cAdvisor) ; Grafana affiche le
dashboard "Mobility - supervision technique" (`monitoring/dashboards/mobility-supervision.json`) : pods prets, pod
Cassandra indisponible, requetes, erreurs 5xx, latence, CPU, memoire. Installation et lecture :
[monitoring/README.md](monitoring/README.md).

Le dashboard metier (Streamlit) montre l'etat de la flotte de velos ; Grafana montre la sante de la plateforme.

## 10. API

Documentation Swagger sur `/docs`.

| Endpoint | Description |
|---|---|
| `GET /api/health` | etat de l'API, PostgreSQL et Cassandra (503 si une base est hors service) |
| `GET /api/kpis` | total, disponibles, batterie moyenne, critiques, desactives, reserves, autonomie moyenne, derniere ingestion |
| `GET /api/vehicles` | vehicules, filtres `battery_max`, `battery_min`, `range_min`, `available`, `vehicle_type`, `limit` |
| `GET /api/vehicle-types` | types presents |
| `GET /api/history?from=&to=` | evolution de la batterie moyenne et des critiques (Cassandra), 24 h par defaut |
| `GET /api/weather` | meteo courante |
| `GET /metrics` | metriques Prometheus |

## 11. Securite

Aucun secret dans Git, les images ou les logs : mots de passe via Secret Kubernetes et credentials Jenkins,
`.env` ignore par Git, conteneurs applicatifs executes en utilisateur non-root, requetes SQL parametrees.

## 12. Remise du projet

| Element a remettre | Ou le trouver |
|---|---|
| Depot GitHub personnel (public, accessible au formateur) | https://github.com/TakeTheLBolt/efrei-real-time-urban-mobility-starter (branche `dev`) |
| Images Docker Hub | `https://hub.docker.com/r/<DOCKERHUB_USER>/um-backend`, `um-data_pipeline`, `um-frontend` |
| Application deployee | cluster Kubernetes Minikube (Docker Desktop) : `kubectl -n mobility port-forward svc/frontend 8501:8501`, puis http://localhost:8501 ; non exposee sur Internet |
| Rapports et captures | execution Jenkins, rapport de couverture et Quality Gate SonarQube, `kubectl get pods,svc,pvc`, dashboard Streamlit, dashboard Grafana, sorties des scenarios Cassandra (`docs/cassandra-tests.md`) |
| Video de 10 minutes | a joindre selon le canal communique par le formateur |

Verifications avant remise :

- `git ls-files | grep "\.env$"` ne renvoie rien : aucun fichier `.env` versionne (seul `.env.example`, sans valeurs reelles).
- Aucun mot de passe, token ou cle dans le depot, les images ou les logs : les secrets vivent dans `.env` (ignore par Git),
  les credentials Jenkins et le Secret Kubernetes `mobility-secrets`.
- Le depot GitHub est public, ou le formateur y a ete invite en lecture.
- Tout code externe reutilise est signale : clients API du starter (`starter/`), images officielles PostgreSQL, Cassandra,
  Jenkins, SonarQube, Prometheus et Grafana.
