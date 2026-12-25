from datetime import datetime
from unittest.mock import MagicMock

import pytest

from domain.weather.pipelines.delete_expired_data import purge_expired_data
from domain.weather.pipelines.general_36hour.update import parse_36hour_records, update as update_36
from domain.weather.pipelines.one_week.update import (
    UPSERT_FORECAST_ONE_WEEK_SQL,
    extract_1week_time_key,
)
from domain.weather.pipelines.three_days.update import (
    UPSERT_FORECAST_THREE_DAYS_SQL,
    extract_3day_time_key,
)
from domain.weather.pipelines.township_sync import sync_township_forecast
from domain.weather.pipelines.utils import get_element_value
from utils.date import TAIPEI_TZ


class FakeDB:
    def __init__(self, locations=None):
        self.locations = locations or []
        self.executed = []
        self.batches = []
        self.connected = False
        self.closed = False

    def connect(self):
        self.connected = True

    def execute(self, query, params=None):
        self.executed.append((query, params))
        if "FROM weather.locations" in query:
            return self.locations
        return []

    def executemany(self, query, params_seq):
        rows = list(params_seq)
        self.batches.append((query, rows))
        return len(rows)

    def close(self):
        self.closed = True


def test_get_element_value_uses_preferred_key_regardless_of_dict_order():
    t_block = {
        "ElementValue": [
            {"WeatherCode": "04", "Weather": "多雲"},
        ]
    }
    assert get_element_value(t_block, element_name="天氣現象") == "多雲"

    uv_block = {
        "ElementValue": [
            {"UVExposureLevel": "高量級", "UVIndex": "6"},
        ]
    }
    assert get_element_value(uv_block, element_name="紫外線指數") == "6"


def test_parse_36hour_records_handles_valid_and_missing_values():
    locations = [
        {
            "locationName": "臺北市",
            "weatherElement": [
                {
                    "elementName": "Wx",
                    "time": [{"startTime": "2026-12-25 18:00:00", "endTime": "2026-12-26 06:00:00", "parameter": {"parameterName": "多雲"}}],
                },
                {
                    "elementName": "PoP",
                    "time": [{"startTime": "2026-12-25 18:00:00", "endTime": "2026-12-26 06:00:00", "parameter": {"parameterName": ""}}],
                },
                {
                    "elementName": "MinT",
                    "time": [{"startTime": "2026-12-25 18:00:00", "endTime": "2026-12-26 06:00:00", "parameter": {"parameterName": "15"}}],
                },
                {
                    "elementName": "MaxT",
                    "time": [{"startTime": "2026-12-25 18:00:00", "endTime": "2026-12-26 06:00:00", "parameter": {"parameterName": "20"}}],
                },
                {
                    "elementName": "CI",
                    "time": [{"startTime": "2026-12-25 18:00:00", "endTime": "2026-12-26 06:00:00", "parameter": {"parameterName": "稍有寒意"}}],
                },
            ],
        }
    ]

    records = parse_36hour_records(locations)
    assert len(records) == 1
    county, st, et, wx, pop, min_t, max_t, ci, desc = records[0]
    assert county == "臺北市"
    assert st == datetime(2026, 12, 25, 18, 0, tzinfo=TAIPEI_TZ)
    assert et == datetime(2026, 12, 26, 6, 0, tzinfo=TAIPEI_TZ)
    assert wx == "多雲"
    assert pop is None
    assert min_t == 15
    assert max_t == 20
    assert ci == "稍有寒意"
    assert "None" not in desc
    assert "降雨機率 未知" in desc


def test_update_36_writes_to_weather_schema():
    client = MagicMock()
    client.get_rest_data.return_value = [
        {
            "records": {
                "location": [
                    {
                        "locationName": "臺北市",
                        "weatherElement": [
                            {
                                "elementName": "Wx",
                                "time": [
                                    {
                                        "startTime": "2026-12-25 18:00:00",
                                        "endTime": "2026-12-26 06:00:00",
                                        "parameter": {"parameterName": "晴時多雲"},
                                    }
                                ],
                            }
                        ],
                    }
                ]
            }
        }
    ]
    db = FakeDB()
    written = update_36(client=client, db_connector=db)

    assert written == 1
    assert len(db.batches) == 1
    assert "weather.forecast_36hour" in db.batches[0][0]
    assert "ticker_id" not in db.batches[0][0]


def test_sync_township_forecast_3day_and_partial_failure():
    client = MagicMock()

    def fake_rest(data_id):
        if data_id == "F-D0047-061":
            return [
                {
                    "records": {
                        "Locations": [
                            {
                                "Location": [
                                    {
                                        "Geocode": "6300100",
                                        "WeatherElement": [
                                            {
                                                "ElementName": "溫度",
                                                "Time": [
                                                    {
                                                        "DataTime": "2026-12-25T18:00:00+08:00",
                                                        "ElementValue": [{"Temperature": "18"}],
                                                    }
                                                ],
                                            }
                                        ],
                                    }
                                ]
                            }
                        ]
                    }
                }
            ]
        raise ConnectionError("timeout")

    client.get_rest_data.side_effect = fake_rest
    db = FakeDB(locations=[{"id": 101, "geocode": "6300100"}])

    with pytest.raises(RuntimeError, match="1/2"):
        sync_township_forecast(
            data_ids={"臺北市": "F-D0047-061", "新北市": "F-D0047-069"},
            upsert_sql=UPSERT_FORECAST_THREE_DAYS_SQL,
            extract_time_key=extract_3day_time_key,
            label="3天鄉鎮逐時預報",
            log=MagicMock(),
            client=client,
            db_connector=db,
        )

    # Good county data is still persisted before raising on partial failure.
    assert len(db.batches) == 1
    rows = db.batches[0][1]
    assert rows == [(101, datetime(2026, 12, 25, 18, 0, tzinfo=TAIPEI_TZ), "溫度", "18")]


def test_sync_township_forecast_1week_success():
    client = MagicMock()
    client.get_rest_data.return_value = [
        {
            "records": {
                "Locations": [
                    {
                        "Location": [
                            {
                                "Geocode": "6300100",
                                "WeatherElement": [
                                    {
                                        "ElementName": "天氣現象",
                                        "Time": [
                                            {
                                                "StartTime": "2026-12-25T18:00:00+08:00",
                                                "EndTime": "2026-12-26T06:00:00+08:00",
                                                "ElementValue": [{"WeatherCode": "02", "Weather": "晴時多雲"}],
                                            }
                                        ],
                                    }
                                ],
                            }
                        ]
                    }
                ]
            }
        }
    ]
    db = FakeDB(locations=[{"id": 101, "geocode": "6300100"}])

    written = sync_township_forecast(
        data_ids={"臺北市": "F-D0047-063"},
        upsert_sql=UPSERT_FORECAST_ONE_WEEK_SQL,
        extract_time_key=extract_1week_time_key,
        label="1週鄉鎮走勢預報",
        log=MagicMock(),
        client=client,
        db_connector=db,
    )

    assert written == 1
    rows = db.batches[0][1]
    assert rows == [
        (
            101,
            datetime(2026, 12, 25, 18, 0, tzinfo=TAIPEI_TZ),
            datetime(2026, 12, 26, 6, 0, tzinfo=TAIPEI_TZ),
            "天氣現象",
            "晴時多雲",
        )
    ]


def test_weather_purge_uses_timestamptz_now():
    db = FakeDB()
    purge_expired_data(db_connector=db)
    assert len(db.executed) == 3
    for query, _ in db.executed:
        assert "AT TIME ZONE" not in query
        assert "NOW() - INTERVAL '1 hour'" in query
