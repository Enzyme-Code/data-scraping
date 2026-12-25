from unittest.mock import MagicMock

import pytest

from cli import air as cli_air
from cli import weather as cli_weather
from script import air_location, init_schema, weather_location


class _DummyCtx:
    def __init__(self, obj):
        self.obj = obj

    def __enter__(self):
        return self.obj

    def __exit__(self, exc_type, exc_val, exc_tb):
        return None


def test_cli_weather_runs_all_steps_and_raises_on_step_failure(monkeypatch):
    db = MagicMock()
    client = MagicMock()
    monkeypatch.setattr(cli_weather, "WeatherClient", lambda: _DummyCtx(client))
    monkeypatch.setattr(cli_weather.PostgreConfig, "from_env", lambda: MagicMock())
    monkeypatch.setattr(cli_weather.DatabaseFactory, "get_connector", lambda cfg: _DummyCtx(db))

    called = []
    monkeypatch.setattr(cli_weather, "update_36", lambda client, db_connector: called.append("36"))
    monkeypatch.setattr(
        cli_weather,
        "update_three_day",
        lambda client, db_connector: (_ for _ in ()).throw(RuntimeError("3d failed")),
    )
    monkeypatch.setattr(cli_weather, "update_one_week", lambda client, db_connector: called.append("1w"))
    monkeypatch.setattr(cli_weather, "purge_expired_data", lambda db_connector: called.append("purge"))

    with pytest.raises(RuntimeError, match="forecast_three_days"):
        cli_weather.run()

    # Remaining independent steps still ran despite one failing.
    assert called == ["36", "1w", "purge"]


def test_cli_air_runs_all_steps_and_raises_on_step_failure(monkeypatch):
    db = MagicMock()
    client = MagicMock()
    monkeypatch.setattr(cli_air, "AirClient", lambda: _DummyCtx(client))
    monkeypatch.setattr(cli_air.PostgreConfig, "from_env", lambda: MagicMock())
    monkeypatch.setattr(cli_air.DatabaseFactory, "get_connector", lambda cfg: _DummyCtx(db))

    called = []
    monkeypatch.setattr(
        cli_air,
        "update",
        lambda client, db_connector: (_ for _ in ()).throw(RuntimeError("air failed")),
    )
    monkeypatch.setattr(cli_air, "purge_expired_data", lambda db_connector: called.append("purge"))

    with pytest.raises(RuntimeError, match="air_observations"):
        cli_air.run()

    assert called == ["purge"]


def test_script_air_location_inserts_into_air_stations():
    client = MagicMock()
    client.get_air_data.return_value = [
        {
            "siteid": "11",
            "county": "臺北市",
            "sitename": "松山",
            "longitude": "121.578",
            "latitude": "25.050",
        }
    ]
    db = MagicMock()

    count = air_location.run_init(client=client, db_connector=db)
    assert count == 1
    sql, rows = db.executemany.call_args[0]
    assert "air.stations" in sql
    assert rows == [(11, "臺北市", "松山", 121.578, 25.05)]


def test_script_weather_location_inserts_into_weather_locations(monkeypatch):
    monkeypatch.setattr(weather_location, "ONE_WEEK_DATA_IDS", {"臺北市": "F-D0047-063"})
    client = MagicMock()
    client.get_rest_data.return_value = [
        {
            "records": {
                "Locations": [
                    {
                        "LocationsName": "臺北市",
                        "Location": [
                            {
                                "Geocode": "6300100",
                                "LocationName": "松山區",
                                "Longitude": "121.55",
                                "Latitude": "25.05",
                            }
                        ],
                    }
                ]
            }
        }
    ]
    db = MagicMock()

    count = weather_location.run_init(client=client, db_connector=db)
    assert count == 1
    sql, rows = db.executemany.call_args[0]
    assert "weather.locations" in sql
    assert rows == [("6300100", "臺北市", "松山區", 121.55, 25.05)]


def test_script_init_schema_applies_schema_only_by_default():
    db = MagicMock()

    applied = init_schema.run_init(db_connector=db)

    assert applied == [init_schema.SCHEMA_SQL_PATH]
    assert db.execute.call_count == 1
    executed_sql = db.execute.call_args[0][0]
    assert "CREATE SCHEMA IF NOT EXISTS weather;" in executed_sql
    assert "CREATE TABLE IF NOT EXISTS air.observations" in executed_sql
    db.connect.assert_not_called()
    db.close.assert_not_called()


def test_script_init_schema_applies_compat_views_when_requested():
    db = MagicMock()

    applied = init_schema.run_init(with_compat_views=True, db_connector=db)

    assert applied == [init_schema.SCHEMA_SQL_PATH, init_schema.COMPAT_VIEWS_SQL_PATH]
    assert db.execute.call_count == 2
    assert "CREATE SCHEMA IF NOT EXISTS weather;" in db.execute.call_args_list[0][0][0]
    assert "CREATE OR REPLACE VIEW air.general_air_pollution" in db.execute.call_args_list[1][0][0]


def test_script_init_schema_raises_when_sql_file_missing(tmp_path):
    db = MagicMock()
    missing_file = tmp_path / "missing.sql"

    with pytest.raises(FileNotFoundError):
        init_schema.run_init(db_connector=db, schema_path=missing_file)

    db.execute.assert_not_called()


def test_script_init_schema_main_parses_flag_and_handles_errors(monkeypatch):
    captured = {}

    def fake_run_init(with_compat_views=False):
        captured["with_compat_views"] = with_compat_views
        return []

    monkeypatch.setattr(init_schema, "run_init", fake_run_init)
    assert init_schema.main(["--with-compat-views"]) == 0
    assert captured["with_compat_views"] is True

    monkeypatch.setattr(
        init_schema,
        "run_init",
        lambda with_compat_views=False: (_ for _ in ()).throw(RuntimeError("db down")),
    )
    assert init_schema.main([]) == 1
