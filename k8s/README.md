# Kubernetes

Manifests du namespace `mobility` : `namespace.yaml`, `postgres.yaml`, `cassandra.yaml` (StatefulSet de 3 pods, RF=3),
`apps.yaml` (backend, pipeline, frontend, ConfigMap). Procedure de deploiement, mise a jour et rollback :
section 7 du [README principal](../README.md). Le Secret `mobility-secrets` n'est jamais versionne.
