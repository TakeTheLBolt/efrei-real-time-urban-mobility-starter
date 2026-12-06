# Docker Hub et deploiement Kubernetes

## Images

| Image | Dockerfile | Lien |
|---|---|---|
| `takethelbolt/um-backend` | `backend/Dockerfile` | https://hub.docker.com/r/takethelbolt/um-backend |
| `takethelbolt/um-data_pipeline` | `data_pipeline/Dockerfile` | https://hub.docker.com/r/takethelbolt/um-data_pipeline |
| `takethelbolt/um-frontend` | `frontend/Dockerfile` | https://hub.docker.com/r/takethelbolt/um-frontend |

Tags : les 8 premiers caracteres du commit (`:<sha8>`) et `:latest`. Chaque version deployee est reliee a son commit.
Les images sont construites depuis la racine du depot, tournent en utilisateur non-root, sans secret.
Verification : `docker pull takethelbolt/um-backend:latest`.

## Manifests (`k8s/`)

Namespace `mobility`.

| Fichier | Contenu |
|---|---|
| `postgres.yaml` | StatefulSet PostgreSQL, service headless, PVC 5 Gi, probes |
| `cassandra.yaml` | StatefulSet de 3 pods, service headless, PVC 5 Gi par pod, seeds `cassandra-0` et `cassandra-1`, probes |
| `apps.yaml` | ConfigMap, backend (2 replicas), pipeline, frontend (Service NodePort), probes, requests et limits |

Le Secret `mobility-secrets` (mot de passe PostgreSQL) n'est jamais versionne : Jenkins le cree a partir de son credential.

## Deploiement

Par Jenkins (etapes Deploiement et Verification). Manuellement :

```bash
kubectl apply -f k8s/namespace.yaml
kubectl -n mobility create secret generic mobility-secrets --from-literal=POSTGRES_PASSWORD='<a choisir>'
kubectl apply -f k8s/postgres.yaml -f k8s/cassandra.yaml
export DOCKERHUB_USER=takethelbolt IMAGE_TAG=<sha8>
envsubst < k8s/apps.yaml | kubectl apply -f -
```

Verification :

```bash
kubectl -n mobility get pods,svc,pvc,endpoints
kubectl -n mobility exec cassandra-0 -- nodetool status          # 3 noeuds UN
kubectl -n mobility port-forward svc/frontend 8501:8501          # http://localhost:8501
```

## Mise a jour et retour arriere

Mise a jour : pousser sur `dev` (Jenkins reconstruit, publie et redeploie) ou relancer `envsubst` avec un nouveau `IMAGE_TAG`.

Retour a une version precedente :

```bash
kubectl -n mobility rollout undo deployment/backend              # idem frontend, pipeline
# ou redeployer un tag precis
export IMAGE_TAG=<ancien sha8>; envsubst < k8s/apps.yaml | kubectl apply -f -
```
