# Monitoring technique (Prometheus et Grafana)

Supervision des composants (pods, ressources, API, Cassandra). Elle est distincte du dashboard
metier Streamlit : celui-ci montre l'etat de la flotte de velos, Grafana montre la sante de la plateforme.

## Installation

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm install monitoring prometheus-community/kube-prometheus-stack -n monitoring --create-namespace \
  -f monitoring/values.yaml --set grafana.adminPassword='<mot de passe a choisir>'
kubectl -n monitoring create configmap mobility-dashboard \
  --from-file=monitoring/dashboards/mobility-supervision.json
kubectl -n monitoring label configmap mobility-dashboard grafana_dashboard=1
kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80   # http://localhost:3000
```

## Lecture du dashboard "Mobility - supervision technique"

| Panneau | Ce qu'il montre | Signal d'alerte |
|---|---|---|
| Pods Cassandra prets | nombre de pods Cassandra Ready | moins de 3 : noeud injoignable |
| Pod indisponible | Ready par pod (1 ou 0) | une courbe a 0 |
| Instances API joignables | `up` du job `mobility-backend` | 0 : API hors service |
| Requetes, erreurs 5xx, latence p95 | metriques `/metrics` de FastAPI | hausse des 5xx ou de la latence |
| CPU, memoire, volumes | ressources par pod et par PVC | proche des limites |

Les metriques de pods et de ressources viennent de kube-state-metrics et cAdvisor (inclus dans la stack).
Limite : pas d'exporter JMX Cassandra, l'etat des noeuds est deduit de la readiness des pods
(sonde `nodetool status`).
