# Pipeline Jenkins

Jenkins et SonarQube tournent dans Docker (`docker-compose.jenkins.yml`). L'image Jenkins (`jenkins/Dockerfile`) embarque
Docker CLI, kubectl, sonar-scanner et Python 3.11 ; elle se configure seule (`jenkins/casc.yaml`) a partir du fichier `.env`.

## Etapes du `Jenkinsfile`

| Etape | Action |
|---|---|
| Checkout | clone le fork, branche `dev` |
| Preparation | Python 3.11 (uv), dependances de `requirements-dev.txt` |
| Tests | pytest, couverture, rapport JUnit |
| Analyse qualite | sonar-scanner, attend le Quality Gate, echoue s'il est rouge |
| Build Docker | construit `um-backend`, `um-data_pipeline`, `um-frontend` |
| Publication | pousse les images sur Docker Hub (sans token, les charge dans Minikube) |
| Deploiement | cree le Secret, applique les manifests avec le tag du commit |
| Verification | rollout des StatefulSets et Deployments, health check de l'API |

Declenchement : interrogation du depot toutes les 2 minutes (`pollSCM`), car un webhook GitHub n'atteint pas un Jenkins local.

## Credentials (crees par `casc.yaml`, valeurs dans `.env`, aucune dans le depot)

| ID | Type | Usage |
|---|---|---|
| `dockerhub-creds` | utilisateur/mot de passe | publication des images |
| `sonar-token` | secret text | analyse SonarQube |
| `postgres-password` | secret text | devient le Secret Kubernetes |
| `kubeconfig` | secret file | acces au cluster |

## Installation

```bash
minikube start --driver=docker --cpus=4 --memory=8192
cp .env.example .env                                              # renseigner les valeurs
docker compose -f docker-compose.jenkins.yml up -d sonarqube
python sonar/setup.py                                             # mot de passe, token, Quality Gate
sh ci/minikube-kubeconfig.sh                                      # acces de Jenkins au cluster
docker compose -f docker-compose.jenkins.yml -f docker-compose.jenkins.minikube.yml up -d --build
```

Jenkins : http://localhost:8080 (utilisateur `admin`, mot de passe `JENKINS_ADMIN_PASSWORD`). Le job `urban-mobility`
est cree automatiquement.

## Variables du fichier `.env`

`JENKINS_ADMIN_PASSWORD`, `SONAR_ADMIN_PASSWORD`, `DOCKERHUB_USER`, `DOCKERHUB_TOKEN`, `REPO_URL`, `POSTGRES_PASSWORD`,
puis `SONAR_TOKEN` et `KUBECONFIG_B64` ajoutes par `sonar/setup.py` et `ci/minikube-kubeconfig.sh`.
