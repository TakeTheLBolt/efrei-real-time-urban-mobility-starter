"""Chargement : PostgreSQL (etat courant) et Cassandra (historique des snapshots).

La synchronisation entre les deux bases est explicite : le pipeline ecrit dans les
deux a chaque ingestion (il n'existe pas de replication native PostgreSQL vers Cassandra).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "database"


def pg_dsn() -> str:
    return (
        f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
        f"port={os.getenv('POSTGRES_PORT', '5432')} "
        f"dbname={os.getenv('POSTGRES_DB', 'mobility')} "
        f"user={os.getenv('POSTGRES_USER', 'mobility')} "
        f"password={os.getenv('POSTGRES_PASSWORD', '')}"
    )


def _records(df: pd.DataFrame) -> list[dict[str, Any]]:
    out = df.astype(object).where(df.notna(), None)
    return out.to_dict("records")


def load_postgres(df: pd.DataFrame, weather: dict[str, Any], ingested_at, conn) -> None:
    """Remplace l'etat courant (upsert + purge des vehicules disparus) dans une transaction."""
    rows = _records(df)
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO vehicles_current
               (bike_id, vehicle_type_id, lat, lon, battery_pct, range_km, is_disabled,
                is_reserved, available, battery_level, last_reported, ingested_at)
               VALUES (%(bike_id)s, %(vehicle_type_id)s, %(lat)s, %(lon)s, %(battery_pct)s,
                %(range_km)s, %(is_disabled)s, %(is_reserved)s, %(available)s,
                %(battery_level)s, %(last_reported)s, %(ingested_at)s)
               ON CONFLICT (bike_id) DO UPDATE SET
                vehicle_type_id=EXCLUDED.vehicle_type_id, lat=EXCLUDED.lat, lon=EXCLUDED.lon,
                battery_pct=EXCLUDED.battery_pct, range_km=EXCLUDED.range_km,
                is_disabled=EXCLUDED.is_disabled, is_reserved=EXCLUDED.is_reserved,
                available=EXCLUDED.available, battery_level=EXCLUDED.battery_level,
                last_reported=EXCLUDED.last_reported, ingested_at=EXCLUDED.ingested_at""",
            rows,
        )
        cur.execute("DELETE FROM vehicles_current WHERE ingested_at < %s", (ingested_at,))
        cur.execute(
            """INSERT INTO weather_current (id, temperature_c, humidity_pct, precipitation_mm,
                wind_kmh, ingested_at)
               VALUES (1, %(temperature_c)s, %(humidity_pct)s, %(precipitation_mm)s,
                %(wind_kmh)s, %(ingested_at)s)
               ON CONFLICT (id) DO UPDATE SET temperature_c=EXCLUDED.temperature_c,
                humidity_pct=EXCLUDED.humidity_pct, precipitation_mm=EXCLUDED.precipitation_mm,
                wind_kmh=EXCLUDED.wind_kmh, ingested_at=EXCLUDED.ingested_at""",
            {**weather, "ingested_at": ingested_at},
        )
        cur.execute(
            "INSERT INTO ingestions (ingested_at, vehicle_count) VALUES (%s, %s)",
            (ingested_at, len(rows)),
        )


def load_cassandra(df: pd.DataFrame, stats: dict[str, Any], ingested_at, session) -> None:
    """Ajoute le snapshot et ses agregats dans Cassandra (ecritures idempotentes)."""
    day = ingested_at.date()
    vehicle_stmt = session.prepare(
        "INSERT INTO mobility.vehicle_snapshots (snapshot_date, ingested_at, bike_id, "
        "vehicle_type_id, lat, lon, battery_pct, range_km, available, battery_level) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    )
    for r in _records(df):
        session.execute(vehicle_stmt, (day, ingested_at, r["bike_id"], r["vehicle_type_id"],
                                       r["lat"], r["lon"], r["battery_pct"], r["range_km"],
                                       r["available"], r["battery_level"]))
    session.execute(
        "INSERT INTO mobility.snapshot_stats (snapshot_date, ingested_at, total, avg_battery, "
        "critical, available) VALUES (%s, %s, %s, %s, %s, %s)",
        (day, ingested_at, stats["total"], stats["avg_battery"], stats["critical"],
         stats["available"]),
    )


def init_schemas(conn, session) -> None:
    """Cree les tables si elles n'existent pas (schemas versionnes dans database/)."""
    with conn.cursor() as cur:
        cur.execute((SCHEMA_DIR / "postgres_schema.sql").read_text(encoding="utf-8"))
    conn.commit()
    lines = (SCHEMA_DIR / "cassandra_schema.cql").read_text(encoding="utf-8").splitlines()
    cql = "\n".join(l for l in lines if not l.lstrip().startswith("--"))
    for stmt in filter(None, (s.strip() for s in cql.split(";"))):
        session.execute(stmt)
