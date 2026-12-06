"""Transformations ETL : nettoyage, validation et normalisation des donnees Dott et meteo.

Regle metier "disponible" : un vehicule est considere disponible s'il n'est ni
desactive ni reserve. C'est une estimation simplifiee, pas une garantie
de disponibilite commerciale.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd

# Boite englobante large autour de Paris (lat_min, lat_max, lon_min, lon_max).
PARIS_BBOX = (48.75, 48.95, 2.20, 2.50)
CRITICAL_THRESHOLD = 20.0
LOW_THRESHOLD = 40.0

COLUMNS = [
    "bike_id", "vehicle_type_id", "lat", "lon", "battery_pct", "range_km",
    "is_disabled", "is_reserved", "available", "battery_level",
    "last_reported", "ingested_at",
]


def battery_level(pct: float) -> str:
    """Classe un niveau de batterie : critical (<20), low (20 a <40), ok (>=40)."""
    if pct < CRITICAL_THRESHOLD:
        return "critical"
    if pct < LOW_THRESHOLD:
        return "low"
    return "ok"


def _to_percent(series: pd.Series) -> pd.Series:
    """Normalise en pourcentage : la source GBFS fournit une fraction entre 0 et 1."""
    values = pd.to_numeric(series, errors="coerce")
    return (values * 100).round(1)


def transform_vehicles(raw: list[dict[str, Any]], ingested_at: datetime) -> pd.DataFrame:
    """Nettoie la liste brute free_bike_status et retourne un DataFrame normalise.

    Lignes rejetees : identifiant absent, doublon (on garde la derniere remontee),
    coordonnees invalides ou hors Paris, batterie absente ou hors [0, 100].
    """
    df = pd.DataFrame(raw)
    if df.empty or "bike_id" not in df:
        return pd.DataFrame(columns=COLUMNS)

    for col in ("vehicle_type_id", "lat", "lon", "current_fuel_percent",
                "current_range_meters", "is_disabled", "is_reserved", "last_reported"):
        if col not in df:
            df[col] = None

    df = df.dropna(subset=["bike_id"])
    df["bike_id"] = df["bike_id"].astype(str)
    df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
    df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
    lat_min, lat_max, lon_min, lon_max = PARIS_BBOX
    df = df[df["lat"].between(lat_min, lat_max) & df["lon"].between(lon_min, lon_max)]

    df["battery_pct"] = _to_percent(df["current_fuel_percent"])
    df = df[df["battery_pct"].between(0, 100)]
    df["range_km"] = (pd.to_numeric(df["current_range_meters"], errors="coerce") / 1000).round(2)

    df["is_disabled"] = df["is_disabled"].astype("boolean").fillna(False).astype(bool)
    df["is_reserved"] = df["is_reserved"].astype("boolean").fillna(False).astype(bool)
    df["available"] = ~df["is_disabled"] & ~df["is_reserved"]
    df["battery_level"] = df["battery_pct"].map(battery_level)
    df["vehicle_type_id"] = df["vehicle_type_id"].fillna("unknown").astype(str)

    df["last_reported"] = pd.to_datetime(
        pd.to_numeric(df["last_reported"], errors="coerce"), unit="s", utc=True
    )
    df = df.sort_values("last_reported").drop_duplicates("bike_id", keep="last")
    df["ingested_at"] = pd.Timestamp(ingested_at)
    return df[COLUMNS].reset_index(drop=True)


def transform_weather(payload: dict[str, Any]) -> dict[str, Any]:
    """Extrait les champs meteo utiles de la reponse Open-Meteo."""
    current = payload["current"]
    return {
        "temperature_c": current.get("temperature_2m"),
        "humidity_pct": current.get("relative_humidity_2m"),
        "precipitation_mm": current.get("precipitation"),
        "wind_kmh": current.get("wind_speed_10m"),
    }


def aggregate(df: pd.DataFrame) -> dict[str, Any]:
    """Indicateurs d'un snapshot, stockes dans Cassandra pour les courbes d'evolution."""
    return {
        "total": int(len(df)),
        "avg_battery": round(float(df["battery_pct"].mean()), 1) if len(df) else 0.0,
        "critical": int((df["battery_level"] == "critical").sum()),
        "available": int(df["available"].sum()),
    }
