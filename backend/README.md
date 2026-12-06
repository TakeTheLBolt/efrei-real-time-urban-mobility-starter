# Backend (FastAPI)

API REST qui lit PostgreSQL (etat courant) et Cassandra (historique). Code : `app.py` (endpoints), `db.py` (acces aux bases).

- Endpoints, filtres et codes d'erreur : voir la section API du [README principal](../README.md).
- Swagger : `http://localhost:8000/docs`. Sante : `/api/health`. Metriques Prometheus : `/metrics`.
- Lancement : `uvicorn backend.app:app --port 8000` (variables `POSTGRES_*` et `CASSANDRA_HOSTS`).
- Tests : `tests/test_backend.py` (bases simulees).
