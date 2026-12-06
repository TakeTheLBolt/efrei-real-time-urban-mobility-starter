-- Cassandra : historique des snapshots. RF=3 sur trois noeuds (datacenter datacenter1).
CREATE KEYSPACE IF NOT EXISTS mobility
  WITH replication = {'class': 'NetworkTopologyStrategy', 'datacenter1': 3};

-- Partition par jour (evite les partitions non bornees), clustering par date de snapshot
-- decroissante puis bike_id : lecture d'un snapshot ou d'une periode d'une journee.
CREATE TABLE IF NOT EXISTS mobility.vehicle_snapshots (
    snapshot_date date,
    ingested_at   timestamp,
    bike_id       text,
    vehicle_type_id text,
    lat           double,
    lon           double,
    battery_pct   double,
    range_km      double,
    available     boolean,
    battery_level text,
    PRIMARY KEY ((snapshot_date), ingested_at, bike_id)
) WITH CLUSTERING ORDER BY (ingested_at DESC, bike_id ASC);

-- Agregats par snapshot pour les courbes d'evolution du dashboard.
CREATE TABLE IF NOT EXISTS mobility.snapshot_stats (
    snapshot_date date,
    ingested_at   timestamp,
    total         int,
    avg_battery   double,
    critical      int,
    available     int,
    PRIMARY KEY ((snapshot_date), ingested_at)
) WITH CLUSTERING ORDER BY (ingested_at DESC);
