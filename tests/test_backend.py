from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend import app as backend_app
from backend import db

client = TestClient(backend_app.app)
NOW = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)


def test_vehicle_where_builds_parametrized_clause():
    where, params = db.vehicle_where(20, 5, 10, True, "bike")
    assert where.count("%(") == 5 and "AND" in where
    assert params == {"battery_max": 20, "battery_min": 5, "range_min": 10,
                      "available": True, "vehicle_type": "bike"}
    assert db.vehicle_where(None, None, None, None, None) == ("", {})


def test_health_ok_and_degraded(monkeypatch):
    monkeypatch.setattr(db, "pg_query", lambda *a, **k: [{"?column?": 1}])
    monkeypatch.setattr(db, "cassandra_ping", lambda: None)
    assert client.get("/api/health").json() == {"status": "ok", "postgres": "up", "cassandra": "up"}

    def down():
        raise RuntimeError("x")

    monkeypatch.setattr(db, "cassandra_ping", down)
    r = client.get("/api/health")
    assert r.status_code == 503 and r.json()["detail"]["cassandra"] == "down"


def test_kpis(monkeypatch):
    row = {"total": 3, "available": 2, "avg_battery": 50.0, "critical": 1, "disabled": 0,
           "reserved": 1, "avg_range_km": 30.0, "last_ingestion": NOW}
    monkeypatch.setattr(db, "pg_query", lambda *a, **k: [row])
    body = client.get("/api/kpis").json()
    assert body["total"] == 3 and body["critical"] == 1


def test_vehicles_passes_filters(monkeypatch):
    seen = {}

    def fake(sql, params=()):
        seen["sql"], seen["params"] = sql, params
        return [{"bike_id": "a"}]

    monkeypatch.setattr(db, "pg_query", fake)
    body = client.get("/api/vehicles", params={"battery_max": 20, "available": "true"}).json()
    assert body["count"] == 1
    assert "battery_pct < %(battery_max)s" in seen["sql"]
    assert seen["params"]["battery_max"] == 20 and seen["params"]["available"] is True


@pytest.mark.parametrize("query", [{"battery_max": 150}, {"range_min": -1}, {"limit": 0}])
def test_vehicles_validation(query):
    assert client.get("/api/vehicles", params=query).status_code == 422


def test_vehicle_types(monkeypatch):
    monkeypatch.setattr(db, "pg_query", lambda *a, **k: [{"vehicle_type_id": "bike"}])
    assert client.get("/api/vehicle-types").json() == {"types": ["bike"]}


def test_db_down_returns_503(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("down")

    monkeypatch.setattr(db, "pg_query", boom)
    assert client.get("/api/kpis").status_code == 503


def test_history(monkeypatch):
    monkeypatch.setattr(db, "cassandra_stats", lambda s, e: [{"avg_battery": 50.0}])
    assert client.get("/api/history").json()["count"] == 1
    r = client.get("/api/history", params={"from": "2026-12-02T00:00:00", "to": "2026-12-01T00:00:00"})
    assert r.status_code == 422

    def boom(s, e):
        raise RuntimeError("down")

    monkeypatch.setattr(db, "cassandra_stats", boom)
    assert client.get("/api/history").status_code == 503


def test_weather(monkeypatch):
    monkeypatch.setattr(db, "pg_query", lambda *a, **k: [{"temperature_c": 8.0}])
    assert client.get("/api/weather").json()["temperature_c"] == 8.0
    monkeypatch.setattr(db, "pg_query", lambda *a, **k: [])
    assert client.get("/api/weather").status_code == 404


def test_metrics_exposed():
    client.get("/api/health")
    assert "http_requests_total" in client.get("/metrics").text
