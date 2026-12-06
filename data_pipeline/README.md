# Pipeline de donnees

`main.py` boucle toutes les `INGEST_INTERVAL_SECONDS` : collecte (clients de `starter/api`, trois tentatives),
`transform.py` (nettoyage, normalisation, regles metier, agregats), `storage.py` (PostgreSQL puis Cassandra).

- Une ingestion sans vehicule valide est annulee ; une ingestion en echec n'arrete pas la boucle.
- Regles et rejets : section "Donnees et regles metier" du [README principal](../README.md).
- Lancement : `python -m data_pipeline.main`. Tests : `tests/test_transform.py`, `tests/test_pipeline.py`.
