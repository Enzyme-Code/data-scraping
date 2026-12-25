from datetime import datetime
from unittest.mock import MagicMock

from domain.air.pipelines.delete_expired_data import purge_expired_data
from domain.air.pipelines.general_air_pollution.update import (
    parse_observation_records,
    update,
)
from utils.date import TAIPEI_TZ


class FakeAirDB:
    def __init__(self, station_ids=None):
        self.station_ids = station_ids or []
        self.executed = []
        self.batches = []

    def connect(self):
        pass

    def execute(self, query, params=None):
        self.executed.append((query, params))
        if "FROM air.stations" in query:
            return [{"site_id": sid} for sid in self.station_ids]
        return []

    def executemany(self, query, params_seq):
        rows = list(params_seq)
        self.batches.append((query, rows))
        return len(rows)

    def close(self):
        pass


def test_parse_observation_records_maps_fields_types_and_filters_unknown_stations():
    raw = [
        {
            "siteid": "11",
            "sitename": "松山",
            "publishtime": "2026-12-25 18:00:00",
            "aqi": "45",
            "pollutant": "",
            "status": "良好",
            "pm10": "28",
            "pm2.5": "12.5",
            "pm2.5_avg": "11.8",
            "so2": "-",
            "co": "0.25",
        },
        {
            "siteid": "999",
            "sitename": "未知測站",
            "publishtime": "2026-12-25 18:00:00",
            "aqi": "30",
        },
    ]

    records = parse_observation_records(raw, active_station_ids={11})
    assert len(records) == 1
    row = records[0]
    assert row[0] == 11
    assert row[1] == datetime(2026, 12, 25, 18, 0, tzinfo=TAIPEI_TZ)
    assert row[2] == 45  # aqi is int
    assert isinstance(row[2], int)
    assert row[3] is None  # empty pollutant -> None
    assert row[4] == "良好"
    assert row[5] is None  # so2 "-" -> None
    assert row[6] == 0.25  # co
    assert row[9] == 28  # pm10 is int
    assert row[10] == 12.5  # pm2.5 -> pm2_5
    assert row[17] == 11.8  # pm2.5_avg -> pm2_5_avg


def test_air_update_writes_to_air_observations():
    client = MagicMock()
    client.get_air_data.return_value = [
        {
            "siteid": "11",
            "sitename": "松山",
            "publishtime": "2026-12-25 18:00:00",
            "aqi": "50",
            "status": "良好",
            "pm2.5": "14.2",
        }
    ]
    db = FakeAirDB(station_ids=[11])

    written = update(client=client, db_connector=db)
    assert written == 1
    client.get_air_data.assert_called_once_with("aqx_p_432", limit=1000)
    assert "air.observations" in db.batches[0][0]
    assert "ticker_id" not in db.batches[0][0]
    assert "updated_at = NOW()" in db.batches[0][0]


def test_air_purge_deletes_from_air_observations():
    db = FakeAirDB()
    purge_expired_data(db_connector=db)
    assert len(db.executed) == 1
    query = db.executed[0][0]
    assert "air.observations" in query
    assert "AT TIME ZONE" not in query
