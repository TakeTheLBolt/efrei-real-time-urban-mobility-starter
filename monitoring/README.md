# Monitoring technique (Prometheus et Grafana)

Supervision des composants (conteneurs, ressources, API, Cassandra). Elle est distincte du dashboard
metier Streamlit : celui-ci montre l'etat de la flotte de velos, Grafana montre la sante de la plateforme.

Prometheus, Grafana et cAdvisor sont dans `docker-compose.yml` ; la config est provisionnee automatiquement.

```bash
export POSTGRES_PASSWORD=<choisir> GRAFANA_PASSWORD=<choisir>
docker compose up -d
# Prometheus http://IP:9090   Grafana http://IP:3000 (admin / GRAFANA_PASSWORD)
```

Dashboard "Mobility - supervision technique" (dossier Mobility) :

| Panneau | Ce qu'il montre | Signal d'alerte |
|---|---|---|
| Noeuds Cassandra actifs | conteneurs Cassandra vus par cAdvisor | moins de 3 : noeud injoignable |
| Conteneur indisponible | 1 = actif, 0 = hors service, par conteneur | une courbe a 0 |
| Instances API joignables | `up` du job `mobility-backend` | 0 : API hors service |
| Requetes, erreurs 5xx, latence p95 | metriques `/metrics` de FastAPI | hausse des 5xx ou de la latence |
| CPU et memoire | ressources par conteneur | proche de la saturation |

Test : `docker stop cassandra3` fait passer le panneau Cassandra a 2.
Limites : cAdvisor demande un hote Linux (la VM) ; pas d'exporter JMX Cassandra, l'etat des noeuds vient de cAdvisor.
