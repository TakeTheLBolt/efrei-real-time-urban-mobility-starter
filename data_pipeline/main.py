"""Point d'entree du pipeline : collecte, transformation, chargement, en boucle."""
from __future__ import annotations

import logging
import os
import time
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from starter.api.dott_api import GBFSError, get_vehicles
from starter.api.weather_api import WeatherAPIError, get_current_weather

from . import storage
from .transform import aggregate, transform_vehicles, transform_weather

log = logging.getLogger("pipeline")
HEARTBEAT = Path(tempfile.gettempdir()) / "last_ingestion"  # lu par la liveness probe Kubernetes
COLLECT_ERRORS = (GBFSError, WeatherAPIError)


def with_retries(func, attempts: int = 3, delay: float = 5.0):
    """Appelle func, reessaie sur erreur de collecte, leve la derniere erreur."""
    for i in range(1, attempts + 1):
        try:
            return func()
        except COLLECT_ERRORS as exc:
            log.warning("tentative %d/%d echouee: %s", i, attempts, exc)
            if i == attempts:
                raise
            time.sleep(delay)


def run_once(conn, session) -> dict:
    """Une ingestion complete. Retourne les agregats du snapshot."""
    ingested_at = datetime.now(timezone.utc).replace(microsecond=0)
    raw = with_retries(get_vehicles)
    weather = transform_weather(with_retries(get_current_weather))
    df = transform_vehicles(raw, ingested_at)
    if df.empty:
        raise ValueError("aucun vehicule valide apres nettoyage, ingestion annulee")
    stats = aggregate(df)
    storage.load_postgres(df, weather, ingested_at, conn)
    storage.load_cassandra(df, stats, ingested_at, session)
    HEARTBEAT.touch()
    log.info("ingestion ok: %s (%d rejetes)", stats, len(raw) - len(df))
    return stats


def connect():  # pragma: no cover - necessite de vraies bases
    import psycopg
    from cassandra.cluster import Cluster

    conn = psycopg.connect(storage.pg_dsn())
    hosts = os.getenv("CASSANDRA_HOSTS", "localhost").split(",")
    session = Cluster(hosts, port=int(os.getenv("CASSANDRA_PORT", "9042"))).connect()
    storage.init_schemas(conn, session)
    return conn, session


def main() -> None:  # pragma: no cover - boucle infinie
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    interval = int(os.getenv("INGEST_INTERVAL_SECONDS", "300"))
    conn, session = connect()
    while True:
        try:
            run_once(conn, session)
        except Exception:  # une ingestion ratee ne doit pas arreter la boucle
            log.exception("ingestion echouee")
        time.sleep(interval)


if __name__ == "__main__":  # pragma: no cover
    main()
