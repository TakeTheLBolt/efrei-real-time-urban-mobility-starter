"""Fonctions pures du dashboard (couleurs, mise en forme), testables sans Streamlit."""
from __future__ import annotations

import pandas as pd

STATUS_LABELS = {"available": "Disponible", "reserved": "Reserve", "disabled": "Desactive"}
LEVEL_ORDER = ["Critique (<20%)", "Faible (20-40%)", "Correct (>=40%)"]


def battery_color(pct: float) -> str:
    """Couleur de marqueur : rouge <20, orange 20 a <40, vert >=40."""
    if pct < 20:
        return "red"
    if pct < 40:
        return "orange"
    return "green"


def battery_label(pct: float) -> str:
    return LEVEL_ORDER[0] if pct < 20 else LEVEL_ORDER[1] if pct < 40 else LEVEL_ORDER[2]


def vehicle_status(row) -> str:
    """Statut unique d'un vehicule (desactive prime sur reserve)."""
    if row["is_disabled"]:
        return STATUS_LABELS["disabled"]
    if row["is_reserved"]:
        return STATUS_LABELS["reserved"]
    return STATUS_LABELS["available"]


def prepare(vehicles: list[dict]) -> pd.DataFrame:
    """DataFrame de vehicules avec colonnes d'affichage (niveau, statut)."""
    df = pd.DataFrame(vehicles)
    if df.empty:
        return df
    df["niveau"] = df["battery_pct"].map(battery_label)
    df["statut"] = df.apply(vehicle_status, axis=1)
    return df


def popup_html(row) -> str:
    return (f"<b>{row['bike_id']}</b><br>Type : {row['vehicle_type_id']}<br>"
            f"Batterie : {row['battery_pct']:.0f} %<br>Autonomie : {row['range_km']:.1f} km<br>"
            f"Statut : {row['statut']}")


def format_ingestion(value: str | None) -> str:
    """Date de derniere ingestion lisible, ou un message si aucune donnee."""
    if not value:
        return "aucune ingestion"
    return pd.Timestamp(value).tz_convert("Europe/Paris").strftime("%d/%m/%Y %H:%M:%S")
