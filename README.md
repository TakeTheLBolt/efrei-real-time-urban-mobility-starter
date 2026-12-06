# Real-Time Urban Mobility Intelligence

EFREI - M2 DE2 - Integration et deploiement continus (CI/CD) - Projet individuel

Plateforme de supervision des velos en libre-service Dott a Paris : collecte periodique de donnees ouvertes
(Dott GBFS, Open-Meteo), stockage PostgreSQL et Cassandra, API FastAPI, tableau de bord Streamlit, supervision
Prometheus et Grafana, et chaine CI/CD complete (Jenkins, SonarQube, Docker Hub, Kubernetes).

## Architecture

```mermaid
flowchart LR
    D[Dott GBFS] --> P[Pipeline Python<br/>collecte, validation, ETL]
    M[Open-Meteo] --> P
    P --> PG[(PostgreSQL<br/>etat courant)]
    P --> C[(Cassandra x3, RF=3<br/>historique)]
    PG --> A[API FastAPI]
    C --> A
    A --> F[Dashboard Streamlit]
    A -. /metrics .-> PR[Prometheus] --> G[Grafana]
    GH[Git push dev] --> J[Jenkins] --> S[SonarQube]
    J --> DH[Docker Hub] --> K[Kubernetes]
```

| Composant | Dossier | Role |
|---|---|---|
| Pipeline ETL | `data_pipeline/` | collecte, nettoyage, normalisation (batterie en %, autonomie en km), chargement des deux bases |
| API | `backend/` | KPI, vehicules filtres, historique, meteo, sante, metriques |
| Dashboard | `frontend/` | KPI, graphiques, carte coloree selon la batterie, filtres, actualisation |
| Schemas | `database/` | PostgreSQL (`postgres_schema.sql`) et Cassandra (`cassandra_schema.cql`) |
| Kubernetes | `k8s/` | StatefulSets PostgreSQL et Cassandra x3, Deployments, Services |
| CI/CD | `Jenkinsfile`, `jenkins/`, `sonar/`, `ci/` | pipeline Jenkins, image Jenkins preconfiguree, configuration SonarQube |
| Supervision | `monitoring/` | dashboard Grafana et valeurs Helm |
| Tests | `tests/` | 42 tests, couverture 93 % |
| Clients API | `starter/` | clients Dott et Open-Meteo (fournis, reutilises par le pipeline) |

## Demarrage rapide (Docker Compose)

```bash
export POSTGRES_PASSWORD=<choisir>
docker compose up -d --build        # postgres, cassandra, pipeline, backend, frontend
```

| Service | URL |
|---|---|
| Dashboard | http://localhost:8501 |
| API et Swagger | http://localhost:8000/docs |

La premiere collecte a lieu au demarrage, une nouvelle toutes les 5 minutes. Les variables d'environnement sont
decrites dans `.env.example` (le vrai `.env` n'est jamais versionne).

## Tests et qualite

```bash
pip install -r requirements-dev.txt
pytest --cov --cov-report=xml        # seuil de couverture : 80 %
python sonar/setup.py                # une fois : projet, token et Quality Gate SonarQube
```

## CI/CD

`Jenkinsfile` : Checkout, Preparation, Tests, Analyse qualite (Quality Gate bloquant), Build Docker, Publication
(Docker Hub), Deploiement (Kubernetes), Verification. Jenkins et SonarQube tournent dans Docker, le cluster est
Minikube (driver Docker) :

```bash
minikube start --driver=docker --cpus=4 --memory=8192
cp .env.example .env                                   # renseigner les valeurs
docker compose -f docker-compose.jenkins.yml up -d sonarqube && python sonar/setup.py
sh ci/minikube-kubeconfig.sh
docker compose -f docker-compose.jenkins.yml -f docker-compose.jenkins.minikube.yml up -d --build
```

Images publiees (tag = commit, plus `latest`) :
[um-backend](https://hub.docker.com/r/takethelbolt/um-backend),
[um-data_pipeline](https://hub.docker.com/r/takethelbolt/um-data_pipeline),
[um-frontend](https://hub.docker.com/r/takethelbolt/um-frontend).

## Documentation

| Document | Contenu |
|---|---|
| [docs/collecte-etl-stockage.md](docs/collecte-etl-stockage.md) | sources, ETL, regle de disponibilite, role de PostgreSQL et Cassandra, cles Cassandra |
| [docs/backend-api.md](docs/backend-api.md) | endpoints, filtres, erreurs, sante, metriques |
| [docs/dashboard-streamlit.md](docs/dashboard-streamlit.md) | indicateurs, graphiques, carte, filtres, actualisation |
| [docs/tests-sonarqube.md](docs/tests-sonarqube.md) | tests, couverture, perimetre exclu, Quality Gate |
| [docs/jenkins-cicd.md](docs/jenkins-cicd.md) | etapes Jenkins, credentials, installation locale |
| [docs/kubernetes-deploiement.md](docs/kubernetes-deploiement.md) | images Docker Hub, manifests, deploiement, mise a jour, rollback |
| [docs/cassandra-tests.md](docs/cassandra-tests.md) | RF=3, topologie, scenarios ONE/QUORUM/ALL avec resultats |
| [docs/monitoring.md](docs/monitoring.md) | Prometheus, Grafana, lecture du dashboard |

## Securite

Aucun secret dans Git, les images ou les logs : mots de passe via Secret Kubernetes et credentials Jenkins,
`.env` ignore par Git, conteneurs applicatifs en utilisateur non-root, requetes SQL parametrees.
