"""API REST FastAPI : KPI, vehicules filtres, historique, meteo, sante."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from prometheus_fastapi_instrumentator import Instrumentator

from . import db

log = logging.getLogger("backend")
app = FastAPI(title="Real-Time Urban Mobility API", version="1.0.0")
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


def _fetch(sql: str, params=()):
    try:
        return db.pg_query(sql, params)
    except Exception as exc:
        log.exception("erreur PostgreSQL")
        raise HTTPException(status_code=503, detail="Base de donnees indisponible") from exc


@app.get("/api/health", tags=["sante"])
def health():
    """Etat de l'API et de ses dependances. 503 si une base est injoignable."""
    status = {}
    for name, check in (("postgres", lambda: db.pg_query("SELECT 1")),
                        ("cassandra", db.cassandra_ping)):
        try:
            check()
            status[name] = "up"
        except Exception:
            status[name] = "down"
    if "down" in status.values():
        raise HTTPException(status_code=503, detail=status)
    return {"status": "ok", **status}


@app.get("/api/kpis", tags=["indicateurs"])
def kpis():
    """Indicateurs globaux de la derniere ingestion."""
    row = _fetch(
        """SELECT count(*) AS total,
                  count(*) FILTER (WHERE available) AS available,
                  coalesce(round(avg(battery_pct)::numeric, 1), 0) AS avg_battery,
                  count(*) FILTER (WHERE battery_pct < 20) AS critical,
                  count(*) FILTER (WHERE is_disabled) AS disabled,
                  count(*) FILTER (WHERE is_reserved) AS reserved,
                  coalesce(round(avg(range_km)::numeric, 1), 0) AS avg_range_km,
                  max(ingested_at) AS last_ingestion
           FROM vehicles_current""")[0]
    return {k: (float(v) if hasattr(v, "quantize") else v) for k, v in row.items()}


@app.get("/api/vehicles", tags=["vehicules"])
def vehicles(
    battery_max: Optional[float] = Query(None, ge=0, le=100, description="batterie strictement inferieure a (%)"),
    battery_min: Optional[float] = Query(None, ge=0, le=100, description="batterie superieure ou egale a (%)"),
    range_min: Optional[float] = Query(None, ge=0, description="autonomie minimale (km)"),
    available: Optional[bool] = None,
    vehicle_type: Optional[str] = None,
    limit: int = Query(5000, ge=1, le=20000),
):
    """Vehicules filtres (carte, tableau, graphiques)."""
    where, params = db.vehicle_where(battery_max, battery_min, range_min, available, vehicle_type)
    rows = _fetch(f"SELECT * FROM vehicles_current{where} ORDER BY battery_pct LIMIT %(limit)s",
                  {**params, "limit": limit})
    return {"count": len(rows), "vehicles": rows}


@app.get("/api/vehicle-types", tags=["vehicules"])
def vehicle_types():
    """Types de vehicules presents (alimente le filtre du dashboard)."""
    rows = _fetch("SELECT DISTINCT vehicle_type_id FROM vehicles_current ORDER BY 1")
    return {"types": [r["vehicle_type_id"] for r in rows]}


@app.get("/api/history", tags=["historique"])
def history(
    start: Optional[datetime] = Query(None, alias="from"),
    end: Optional[datetime] = Query(None, alias="to"),
):
    """Evolution de la batterie moyenne et des vehicules critiques (24 h par defaut)."""
    end = end or datetime.now(timezone.utc)
    start = start or end - timedelta(hours=24)
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    if start > end:
        raise HTTPException(status_code=422, detail="'from' doit preceder 'to'")
    try:
        points = db.cassandra_stats(start, end)
    except Exception as exc:
        log.exception("erreur Cassandra")
        raise HTTPException(status_code=503, detail="Historique indisponible") from exc
    return {"count": len(points), "points": points}


@app.get("/api/weather", tags=["meteo"])
def weather():
    """Meteo courante a Paris (derniere ingestion)."""
    rows = _fetch("SELECT * FROM weather_current")
    if not rows:
        raise HTTPException(status_code=404, detail="Aucune donnee meteo")
    return rows[0]
