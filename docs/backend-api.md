# API backend (FastAPI)

Code : `backend/app.py` (endpoints), `backend/db.py` (acces PostgreSQL et Cassandra). Swagger : `/docs`.

| Endpoint | Description |
|---|---|
| `GET /api/health` | etat de l'API, PostgreSQL et Cassandra ; 503 si une base est injoignable |
| `GET /api/kpis` | total, disponibles, batterie moyenne, critiques (< 20 %), desactives, reserves, autonomie moyenne, derniere ingestion |
| `GET /api/vehicles` | vehicules filtres, tries par batterie croissante |
| `GET /api/vehicle-types` | types de vehicules presents |
| `GET /api/history?from=&to=` | evolution de la batterie moyenne et des critiques depuis Cassandra, 24 h par defaut |
| `GET /api/weather` | meteo courante |
| `GET /metrics` | metriques Prometheus (requetes, latence, erreurs) |

## Filtres de `/api/vehicles`

`battery_max` (strictement inferieur, %), `battery_min` (superieur ou egal, %), `range_min` (km), `available` (true ou false),
`vehicle_type`, `limit` (1 a 20000, 5000 par defaut). Exemple des vehicules critiques :
`/api/vehicles?battery_max=20`.

## Erreurs

| Code | Cas |
|---|---|
| 422 | parametre invalide (batterie hors 0 a 100, autonomie negative, `from` apres `to`) |
| 404 | aucune donnee meteo |
| 503 | base de donnees injoignable |

Les requetes SQL sont parametrees (aucune concatenation de valeurs utilisateur).

## Lancement

```bash
uvicorn backend.app:app --port 8000      # variables POSTGRES_* et CASSANDRA_HOSTS
```
