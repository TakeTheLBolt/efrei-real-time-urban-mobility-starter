# Collecte, ETL et stockage

## Sources

| Source | Donnees | Adresse |
|---|---|---|
| Dott GBFS Paris | flux `free_bike_status` : identifiant, type, position, batterie, autonomie, desactive, reserve, derniere remontee | https://gbfs.api.ridedott.com/public/v2/paris/gbfs.json |
| Open-Meteo | temperature, humidite, precipitations, vent a Paris | https://api.open-meteo.com/v1/forecast |

Le flux public ne liste que les vehicules libres : en pratique les compteurs desactives et reserves restent proches de 0.

## Pipeline (`data_pipeline/`)

`main.py` boucle toutes les `INGEST_INTERVAL_SECONDS` (300 par defaut) :

1. **Collecte** avec les clients de `starter/api` ; trois tentatives par source, erreur journalisee sinon.
2. **Transformation** (`transform.py`, Pandas) :
   - batterie : `current_fuel_percent * 100` (%) ; autonomie : `current_range_meters / 1000` (km) ;
   - rejets : identifiant absent, doublon (la derniere remontee est conservee), coordonnees invalides ou hors Paris,
     batterie absente ou hors 0 a 100 ;
   - `last_reported` converti en date, horodatage `ingested_at` du snapshot.
3. **Chargement** (`storage.py`) dans PostgreSQL puis Cassandra.

Une ingestion sans vehicule valide est annulee. Une ingestion en echec n'arrete pas la boucle.

## Regles metier

- **Disponible** = ni desactive, ni reserve. C'est une estimation simplifiee, pas une garantie de disponibilite commerciale.
- Niveaux de batterie : critique (< 20 %), faible (20 a < 40 %), correct (>= 40 %).

## Role des deux bases

| Base | Role | Pourquoi |
|---|---|---|
| PostgreSQL | etat courant (1 ligne par vehicule), meteo, journal des ingestions | filtres et agregations relationnels sur la derniere photo de la flotte |
| Cassandra | historique des snapshots | ecritures rapides en continu, lecture par periode, replication RF=3 |

Alimentation : a chaque ingestion le pipeline ecrit explicitement dans les deux bases (pas de replication native entre elles).

### PostgreSQL (`database/postgres_schema.sql`)

- `vehicles_current` : cle `bike_id`, upsert a chaque ingestion, purge des vehicules disparus.
- `weather_current` : une seule ligne, mise a jour.
- `ingestions` : une ligne par ingestion, source de la date de derniere ingestion.

### Cassandra (`database/cassandra_schema.cql`)

- Keyspace `mobility` : `NetworkTopologyStrategy`, `datacenter1: 3` (RF=3).
- `vehicle_snapshots` : partition `(snapshot_date)` (une partition par jour, bornee), clustering `ingested_at DESC, bike_id` :
  lecture d'un snapshot ou d'une periode.
- `snapshot_stats` : agregats d'un snapshot (total, batterie moyenne, critiques, disponibles), partition `(snapshot_date)`,
  clustering `ingested_at DESC`, pour les courbes d'evolution.

Les schemas sont crees au demarrage du pipeline.
