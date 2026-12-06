"""Acces aux donnees : PostgreSQL (etat courant) et Cassandra (historique)."""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta
from functools import lru_cache
from typing import Any

from data_pipeline.storage import pg_dsn


def pg_query(sql: str, params: tuple | dict = ()) -> list[dict[str, Any]]:  # pragma: no cover
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(pg_dsn(), row_factory=dict_row, connect_timeout=5) as conn:
        return conn.execute(sql, params).fetchall()


@lru_cache(maxsize=1)
def _cassandra_session():  # pragma: no cover
    from cassandra.cluster import Cluster

    hosts = os.getenv("CASSANDRA_HOSTS", "localhost").split(",")
    return Cluster(hosts, port=int(os.getenv("CASSANDRA_PORT", "9042"))).connect("mobility")


def cassandra_stats(start: datetime, end: datetime) -> list[dict[str, Any]]:  # pragma: no cover
    """Agregats des snapshots entre deux dates (une requete par jour de partition)."""
    session = _cassandra_session()
    rows: list[dict[str, Any]] = []
    day = start.date()
    while day <= end.date():
        rows += [r._asdict() for r in session.execute(
            "SELECT ingested_at, total, avg_battery, critical, available "
            "FROM snapshot_stats WHERE snapshot_date=%s AND ingested_at>=%s AND ingested_at<=%s",
            (day, start, end))]
        day += timedelta(days=1)
    return sorted(rows, key=lambda r: r["ingested_at"])


def cassandra_ping() -> None:  # pragma: no cover
    _cassandra_session().execute("SELECT now() FROM system.local")


def vehicle_where(battery_max, battery_min, range_min, available, vehicle_type):
    """Construit la clause WHERE parametree des filtres vehicules."""
    clauses, params = [], {}
    if battery_max is not None:
        clauses.append("battery_pct < %(battery_max)s"); params["battery_max"] = battery_max
    if battery_min is not None:
        clauses.append("battery_pct >= %(battery_min)s"); params["battery_min"] = battery_min
    if range_min is not None:
        clauses.append("range_km >= %(range_min)s"); params["range_min"] = range_min
    if available is not None:
        clauses.append("available = %(available)s"); params["available"] = available
    if vehicle_type:
        clauses.append("vehicle_type_id = %(vehicle_type)s"); params["vehicle_type"] = vehicle_type
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params
