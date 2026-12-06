from contextlib import contextmanager
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from data_pipeline import main as pipeline
from data_pipeline import storage
from data_pipeline.transform import transform_vehicles
from starter.api.dott_api import GBFSError

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
RAW = [{"bike_id": "a", "vehicle_type_id": "bike", "lat": 48.85, "lon": 2.35,
        "current_fuel_percent": 0.1, "current_range_meters": 5000,
        "is_disabled": False, "is_reserved": False, "last_reported": 1796126400}]
WEATHER = {"current": {"temperature_2m": 8.0, "relative_humidity_2m": 80,
                       "precipitation": 0.0, "wind_speed_10m": 9.0}}


def fake_conn():
    conn = MagicMock()

    @contextmanager
    def tx():
        yield

    conn.transaction = tx
    return conn


def test_run_once_loads_both_databases(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "get_vehicles", lambda: RAW)
    monkeypatch.setattr(pipeline, "get_current_weather", lambda: WEATHER)
    conn, session = fake_conn(), MagicMock()
    monkeypatch.setattr(pipeline, "HEARTBEAT", tmp_path / "hb")
    stats = pipeline.run_once(conn, session)
    assert (tmp_path / "hb").exists()
    assert stats["critical"] == 1
    cur = conn.cursor.return_value.__enter__.return_value
    cur.executemany.assert_called_once()
    assert cur.execute.call_count == 3  # purge, meteo, ingestion
    assert session.execute.call_count == 2  # 1 vehicule + 1 agregat


def test_run_once_rejects_empty_snapshot(monkeypatch):
    monkeypatch.setattr(pipeline, "get_vehicles", lambda: [])
    monkeypatch.setattr(pipeline, "get_current_weather", lambda: WEATHER)
    with pytest.raises(ValueError):
        pipeline.run_once(fake_conn(), MagicMock())


def test_retries_then_succeeds(monkeypatch):
    monkeypatch.setattr(pipeline.time, "sleep", lambda s: None)
    calls = iter([GBFSError("boom"), "ok"])

    def flaky():
        v = next(calls)
        if isinstance(v, Exception):
            raise v
        return v

    assert pipeline.with_retries(flaky) == "ok"


def test_retries_exhausted(monkeypatch):
    monkeypatch.setattr(pipeline.time, "sleep", lambda s: None)

    def always():
        raise GBFSError("down")

    with pytest.raises(GBFSError):
        pipeline.with_retries(always, attempts=2)


def test_init_schemas_and_dsn(monkeypatch):
    conn, session = MagicMock(), MagicMock()
    storage.init_schemas(conn, session)
    executed = [c.args[0] for c in session.execute.call_args_list]
    assert len(executed) == 3 and executed[0].startswith("CREATE KEYSPACE")
    assert all("--" not in s for s in executed)
    monkeypatch.setenv("POSTGRES_HOST", "pg")
    assert "host=pg" in storage.pg_dsn()


def test_records_converts_nan_to_none():
    df = transform_vehicles([{**RAW[0], "current_range_meters": None}], NOW)
    assert storage._records(df)[0]["range_km"] is None
