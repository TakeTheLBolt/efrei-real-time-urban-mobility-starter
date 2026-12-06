# Real-Time Urban Mobility Intelligence

Projet individuel EFREI M2 DE2 (Integration et deploiement continus). Plateforme qui collecte les
vehicules en libre-service Dott a Paris et la meteo, les stocke, les expose via une API et un dashboard,
avec une chaine CI/CD complete (Jenkins, SonarQube, Docker Hub, Kubernetes) et une supervision Prometheus/Grafana.

## Architecture

```
Dott GBFS + Open-Meteo
        |  (toutes les 5 min)
   data_pipeline (Python, Pandas)
     |-- PostgreSQL : etat courant (1 ligne par velo), meteo, journal des ingestions
     '-- Cassandra (3 noeuds, RF=3) : historique des snapshots
        |
   backend (FastAPI)  --->  frontend (Streamlit)
        |
   /metrics ---> Prometheus ---> Grafana
```

| Dossier | Role |
|---|---|
| `starter/` | clients API Dott et Open-Meteo (fournis, reutilises par le pipeline) |
| `data_pipeline/` | collecte, nettoyage, normalisation, chargement dans les deux bases |
| `database/` | schemas PostgreSQL (`.sql`) et Cassandra (`.cql`) |
| `backend/` | API REST FastAPI |
| `frontend/` | dashboard Streamlit |
| `k8s/` | manifests Kubernetes (namespace, PostgreSQL, Cassandra, applications) |
| `monitoring/` | Prometheus/Grafana (values Helm, dashboard JSON) |
| `scripts/` | scenarios de coherence Cassandra |
| `Jenkinsfile`, `jenkins/`, `sonar/` | pipeline CI/CD, image Jenkins preconfiguree, configuration SonarQube |

## Choix technologiques

- **Streamlit** pour le dashboard (Python de bout en bout, Folium pour la carte, Plotly pour les graphiques).
- **PostgreSQL** pour l'etat courant : requetes de filtrage et d'agregation sur la derniere ingestion.
- **Cassandra** pour l'historique : ecritures rapides de snapshots. Table `vehicle_snapshots`, partition par jour
  `(snapshot_date)`, clustering `(ingested_at DESC, bike_id)` ; table `snapshot_stats` pour les courbes d'evolution.
  L'alimentation est explicite : le pipeline ecrit dans les deux bases a chaque ingestion (pas de replication native entre elles).
- **Minikube** (driver Docker) pour Kubernetes, Jenkins et SonarQube en conteneurs : tout tourne dans Docker Desktop.

## Donnees et regles metier

- Source vehicules : flux GBFS `free_bike_status`. Le flux public ne liste que les velos libres : en pratique
  les compteurs desactives et reserves sont proches de 0.
- Normalisation : batterie `current_fuel_percent * 100` (%), autonomie `current_range_meters / 1000` (km).
- Rejets : identifiant absent, doublon (derniere remontee conservee), coordonnees hors Paris, batterie absente ou hors 0 a 100.
- **Disponible** = non desactive et non reserve. Estimation simplifiee, pas une garantie de disponibilite commerciale.
- Niveaux : critique (< 20 %, rouge), faible (20 a < 40 %, orange), correct (>= 40 %, vert).
- Meteo : temperature, humidite, precipitations, vent (Open-Meteo).

## API

Documentation Swagger sur `/docs`.

| Endpoint | Description |
|---|---|
| `GET /api/health` | etat de l'API, PostgreSQL et Cassandra (503 si une base est hors service) |
| `GET /api/kpis` | total, disponibles, batterie moyenne, critiques, desactives, reserves, autonomie moyenne, derniere ingestion |
| `GET /api/vehicles` | vehicules, filtres `battery_max`, `battery_min`, `range_min`, `available`, `vehicle_type`, `limit` |
| `GET /api/vehicle-types` | types presents |
| `GET /api/history?from=&to=` | evolution (Cassandra), 24 h par defaut |
| `GET /api/weather` | meteo courante |
| `GET /metrics` | metriques Prometheus |

## Lancement local

Prerequis : Docker, Python 3.11+.

```bash
export POSTGRES_PASSWORD=<choisir>
docker compose up --build
# dashboard http://localhost:8501   API http://localhost:8000/docs
```

Variables d'environnement (voir `.env.example`, ne jamais committer de vraies valeurs) :
`POSTGRES_HOST`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `CASSANDRA_HOSTS`,
`INGEST_INTERVAL_SECONDS`, `API_URL`.

## Tests et qualite

```bash
pip install -r requirements-dev.txt
pytest --cov --cov-report=xml
```

- Tests : transformations ETL, regles metier, chargement (bases simulees), endpoints API, helpers du dashboard.
- Couverture mesuree en local : environ 93 %. Seuil exige : 80 %.
- Exclus de la couverture (`sonar-project.properties`, `.coveragerc`) : `starter/main.py` (demo du starter) et
  `frontend/app.py` (assemblage Streamlit ; la logique testable est dans `frontend/helpers.py`).
- Quality Gate SonarQube : couverture >= 80 %, duplication < 3 %, aucun bug ni vulnerabilite bloquants.

## CI/CD locale (Jenkins, SonarQube et Minikube dans Docker Desktop)

Tout tourne dans Docker Desktop : Jenkins et SonarQube sont des conteneurs (`docker-compose.jenkins.yml`),
Kubernetes est Minikube lance avec le driver Docker. Jenkins est configure automatiquement (`jenkins/casc.yaml`)
a partir du fichier `.env` (copie de `.env.example`, jamais versionne).

```bash
# 1. Cluster Kubernetes dans Docker (une fois)
minikube start --driver=docker --cpus=4 --memory=8192
# 2. SonarQube, puis sa configuration (mot de passe, token, Quality Gate, webhook)
cp .env.example .env     # renseigner les valeurs
docker compose -f docker-compose.jenkins.yml up -d sonarqube
python sonar/setup.py
# 3. Acces de Jenkins au cluster, puis Jenkins
sh ci/minikube-kubeconfig.sh
docker compose -f docker-compose.jenkins.yml -f docker-compose.jenkins.minikube.yml up -d --build
# Jenkins : http://localhost:8080 (admin / JENKINS_ADMIN_PASSWORD), SonarQube : http://localhost:9000
```

Le job `urban-mobility` (branche `dev` de ton fork) est cree automatiquement. Lancer un build.

Etapes du `Jenkinsfile` : Checkout, Preparation (Python 3.11, dependances), Tests (couverture), Analyse qualite
(Quality Gate bloquant), Build Docker, Publication Docker Hub, Deploiement Minikube, Verification (rollouts et health check).

Credentials crees par `jenkins/casc.yaml` (valeurs dans `.env`, aucune dans le depot) :

| ID | Type | Usage |
|---|---|---|
| `dockerhub-creds` | utilisateur/mot de passe | push des images |
| `sonar-token` | secret text | analyse SonarQube |
| `postgres-password` | secret text | devient le Secret Kubernetes |
| `kubeconfig` | secret file | acces a Minikube |

Images publiees : `<DOCKERHUB_USER>/um-backend`, `um-data_pipeline`, `um-frontend`, taguees avec les 8 premiers
caracteres du commit (`:<sha8>`) et `:latest`.

## Deploiement Kubernetes (Minikube)

Le deploiement est fait par Jenkins. Manuellement :

```bash
kubectl apply -f k8s/namespace.yaml
kubectl -n mobility create secret generic mobility-secrets --from-literal=POSTGRES_PASSWORD='<a choisir>'
kubectl apply -f k8s/postgres.yaml -f k8s/cassandra.yaml
export DOCKERHUB_USER=<compte> IMAGE_TAG=<sha8>
envsubst < k8s/apps.yaml | kubectl apply -f -
kubectl -n mobility get pods,svc,pvc,endpoints
kubectl -n mobility port-forward svc/frontend 8501:8501   # dashboard : http://localhost:8501
```

Mise a jour : pousser sur `dev` (Jenkins reconstruit et redeploie) ou relancer `envsubst` avec un nouveau `IMAGE_TAG`.

Retour a une version precedente :

```bash
kubectl -n mobility rollout undo deployment/backend       # idem frontend, pipeline
# ou redeployer un tag precis
export IMAGE_TAG=<ancien sha8>; envsubst < k8s/apps.yaml | kubectl apply -f -
```

## Cassandra : replication et coherence

- Keyspace `mobility` : `NetworkTopologyStrategy`, `datacenter1: 3` (RF=3).
- StatefulSet de 3 pods (`cassandra-0..2`), service headless `cassandra`, un PVC de 5 Gi par pod.
- **RF** (facteur de replication) : nombre de copies de chaque donnee dans le cluster (ici 3).
  **CL** (niveau de coherence) : nombre de replicas qui doivent repondre a une operation donnee (ONE = 1, QUORUM = 2, ALL = 3).
  Le RF est un choix de stockage, le CL un choix par requete.
- Protocole et resultats des 5 scenarios : [docs/cassandra-tests.md](docs/cassandra-tests.md).

## Monitoring

Voir [monitoring/README.md](monitoring/README.md). Le dashboard metier (Streamlit) montre l'etat de la flotte ;
Grafana supervise la plateforme (pods, Cassandra, API, ressources).

## Securite

Aucun secret dans Git ni dans les images : mots de passe via Secret Kubernetes et credentials Jenkins,
`.env` ignore par Git, conteneurs executes en utilisateur non-root.
