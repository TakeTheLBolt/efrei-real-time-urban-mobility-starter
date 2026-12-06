from datetime import datetime, timezone

import pytest

from data_pipeline.transform import (
    aggregate, battery_level, transform_vehicles, transform_weather,
)

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def bike(**kw):
    base = {"bike_id": "a", "vehicle_type_id": "bike", "lat": 48.85, "lon": 2.35,
            "current_fuel_percent": 0.5, "current_range_meters": 40000,
            "is_disabled": False, "is_reserved": False, "last_reported": 1796126400}
    base.update(kw)
    return base


@pytest.mark.parametrize("pct,level", [(0, "critical"), (19.9, "critical"),
                                       (20, "low"), (39.9, "low"), (40, "ok"), (100, "ok")])
def test_battery_level(pct, level):
    assert battery_level(pct) == level


def test_units_and_rules():
    df = transform_vehicles([bike(current_fuel_percent=0.18, current_range_meters=14500,
                                  is_reserved=True)], NOW)
    row = df.iloc[0]
    assert row.battery_pct == 18.0
    assert row.range_km == 14.5
    assert row.battery_level == "critical"
    assert not row.available


def test_rejects_invalid_rows():
    raw = [bike(bike_id="ok"), bike(bike_id=None), bike(bike_id="far", lat=10.0),
           bike(bike_id="nolat", lat="x"), bike(bike_id="nobat", current_fuel_percent=None),
           bike(bike_id="big", current_fuel_percent=1.5)]
    assert list(transform_vehicles(raw, NOW).bike_id) == ["ok"]


def test_dedup_keeps_latest():
    raw = [bike(last_reported=100, current_fuel_percent=0.1),
           bike(last_reported=200, current_fuel_percent=0.9)]
    df = transform_vehicles(raw, NOW)
    assert len(df) == 1 and df.iloc[0].battery_pct == 90.0


def test_missing_optional_columns_and_empty():
    df = transform_vehicles([{"bike_id": "x", "lat": 48.85, "lon": 2.35,
                              "current_fuel_percent": 0.5}], NOW)
    assert df.iloc[0].vehicle_type_id == "unknown" and df.iloc[0].available
    assert transform_vehicles([], NOW).empty
    assert transform_vehicles([{"foo": 1}], NOW).empty


def test_weather_and_aggregate():
    w = transform_weather({"current": {"temperature_2m": 8.0, "relative_humidity_2m": 80,
                                       "precipitation": 0.0, "wind_speed_10m": 9.0}})
    assert w == {"temperature_c": 8.0, "humidity_pct": 80, "precipitation_mm": 0.0, "wind_kmh": 9.0}
    df = transform_vehicles([bike(bike_id="1", current_fuel_percent=0.1),
                             bike(bike_id="2", current_fuel_percent=0.7)], NOW)
    assert aggregate(df) == {"total": 2, "avg_battery": 40.0, "critical": 1, "available": 2}
    assert aggregate(df.iloc[0:0])["avg_battery"] == 0.0
