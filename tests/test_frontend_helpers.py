import pytest

from frontend import helpers


@pytest.mark.parametrize("pct,color", [(0, "red"), (19.9, "red"), (20, "orange"),
                                       (39.9, "orange"), (40, "green"), (100, "green")])
def test_battery_color(pct, color):
    assert helpers.battery_color(pct) == color


def test_prepare_and_status():
    rows = [{"bike_id": "a", "battery_pct": 10, "is_disabled": False, "is_reserved": True,
             "vehicle_type_id": "bike", "range_km": 5.0},
            {"bike_id": "b", "battery_pct": 50, "is_disabled": True, "is_reserved": True,
             "vehicle_type_id": "bike", "range_km": 40.0},
            {"bike_id": "c", "battery_pct": 30, "is_disabled": False, "is_reserved": False,
             "vehicle_type_id": "bike", "range_km": 20.0}]
    df = helpers.prepare(rows)
    assert list(df.statut) == ["Reserve", "Desactive", "Disponible"]
    assert list(df.niveau) == [helpers.LEVEL_ORDER[0], helpers.LEVEL_ORDER[2], helpers.LEVEL_ORDER[1]]
    assert helpers.prepare([]).empty
    assert "10 %" in helpers.popup_html(df.iloc[0])


def test_format_ingestion():
    assert helpers.format_ingestion(None) == "aucune ingestion"
    assert helpers.format_ingestion("2026-12-01T12:00:00+00:00") == "01/12/2026 13:00:00"
