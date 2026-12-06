# Stockage des donnees

- `postgres_schema.sql` : `vehicles_current` (1 ligne par vehicule, upsert), `weather_current`, `ingestions` (date de derniere ingestion).
- `cassandra_schema.cql` : keyspace `mobility` (RF=3, `NetworkTopologyStrategy`), `vehicle_snapshots` et `snapshot_stats`.

Cles Cassandra : partition `(snapshot_date)` (une partition par jour, bornee), clustering `ingested_at DESC` puis `bike_id`
pour lire un snapshot ou une periode. `snapshot_stats` garde les agregats d'un snapshot pour les courbes d'evolution.

Alimentation : le pipeline ecrit explicitement dans les deux bases a chaque ingestion (pas de replication native entre elles).
Les schemas sont crees au demarrage du pipeline.
