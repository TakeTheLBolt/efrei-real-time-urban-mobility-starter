"""Dashboard metier Streamlit : consomme uniquement l'API FastAPI."""
import os

import folium
import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from streamlit_folium import st_folium

from frontend.helpers import (LEVEL_ORDER, battery_color, format_ingestion, popup_html,
                              prepare)

API_URL = os.getenv("API_URL", "http://localhost:8000").rstrip("/")
COLORS = {LEVEL_ORDER[0]: "#d62728", LEVEL_ORDER[1]: "#ff7f0e", LEVEL_ORDER[2]: "#2ca02c"}

st.set_page_config(page_title="Urban Mobility Intelligence", layout="wide")


def api(path: str, **params):
    try:
        r = requests.get(f"{API_URL}{path}", params=params, timeout=15)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as exc:
        st.error(f"API indisponible ({path}) : {exc}")
        return None


st.title("Real-Time Urban Mobility Intelligence : Paris")

with st.sidebar:
    st.header("Filtres")
    critical_only = st.button("Batterie < 20 % uniquement")
    battery = st.slider("Batterie (%)", 0, 100, (0, 100))
    min_range = st.number_input("Autonomie minimale (km)", 0.0, 200.0, 0.0)
    avail = st.selectbox("Disponibilite", ["Tous", "Disponibles", "Indisponibles"])
    types = (api("/api/vehicle-types") or {}).get("types", [])
    vtype = st.selectbox("Type de vehicule", ["Tous"] + types)
    hours = st.selectbox("Periode de l'historique", [1, 6, 24, 72], index=2,
                         format_func=lambda h: f"{h} h")
    auto = st.toggle("Actualisation automatique (60 s)", value=True)
    st.button("Actualiser maintenant")


@st.fragment(run_every=60 if auto else None)
def dashboard():
    kpis = api("/api/kpis")
    if not kpis:
        return
    st.caption(f"Derniere ingestion : {format_ingestion(kpis['last_ingestion'])}")

    cols = st.columns(7)
    for col, (label, key) in zip(cols, [
            ("Vehicules", "total"), ("Disponibles", "available"),
            ("Batterie moyenne (%)", "avg_battery"), ("Critiques (<20 %)", "critical"),
            ("Desactives", "disabled"), ("Reserves", "reserved"),
            ("Autonomie moy. (km)", "avg_range_km")]):
        col.metric(label, kpis[key])

    params = {"battery_min": battery[0], "range_min": min_range or None,
              "vehicle_type": None if vtype == "Tous" else vtype,
              "available": {"Disponibles": True, "Indisponibles": False}.get(avail)}
    params["battery_max"] = 20 if critical_only else (battery[1] + 0.01 if battery[1] < 100 else None)
    data = api("/api/vehicles", **{k: v for k, v in params.items() if v is not None})
    df = prepare((data or {}).get("vehicles", []))
    if df.empty:
        st.warning("Aucun vehicule pour ces filtres.")
        return

    c1, c2, c3 = st.columns(3)
    c1.plotly_chart(px.histogram(df, x="niveau", color="niveau", color_discrete_map=COLORS,
                                 category_orders={"niveau": LEVEL_ORDER},
                                 title="Niveaux de batterie"), use_container_width=True)
    c2.plotly_chart(px.histogram(df, x="range_km", nbins=20, title="Distribution des autonomies (km)"),
                    use_container_width=True)
    c3.plotly_chart(px.pie(df, names="statut", title="Repartition des statuts"),
                    use_container_width=True)

    history = (api("/api/history", **{"from": (pd.Timestamp.utcnow() - pd.Timedelta(hours=hours)).isoformat()})
               or {}).get("points", [])
    if history:
        h = pd.DataFrame(history)
        h1, h2 = st.columns(2)
        h1.plotly_chart(px.line(h, x="ingested_at", y="avg_battery", title="Evolution de la batterie moyenne (%)"),
                        use_container_width=True)
        h2.plotly_chart(px.line(h, x="ingested_at", y="critical", title="Evolution des vehicules critiques"),
                        use_container_width=True)
    else:
        st.info("Pas encore d'historique sur cette periode.")

    m = folium.Map(location=[48.8566, 2.3522], zoom_start=12)
    for _, row in df.iterrows():
        folium.CircleMarker([row["lat"], row["lon"]], radius=5, color=battery_color(row["battery_pct"]),
                            fill=True, fill_opacity=0.8,
                            popup=folium.Popup(popup_html(row), max_width=250)).add_to(m)
    st_folium(m, height=520, use_container_width=True, returned_objects=[])
    st.dataframe(df[["bike_id", "vehicle_type_id", "battery_pct", "range_km", "statut"]],
                 use_container_width=True)


dashboard()
