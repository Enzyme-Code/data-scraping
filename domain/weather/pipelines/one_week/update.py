import datetime
from typing import Optional

from domain.weather.pipelines.config import ONE_WEEK_DATA_IDS
from domain.weather.pipelines.township_sync import sync_township_forecast
from domain.weather.providers.client import WeatherClient
from storage import DatabaseConnector
from utils.date import parse_taipei_datetime
from utils.logger import set_log

log = set_log(project_name="weather/forecast_1week")

UPSERT_FORECAST_ONE_WEEK_SQL = """
    INSERT INTO weather.forecast_one_week (
        location_id,
        start_time,
        end_time,
        element_name,
        element_value
    )
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (location_id, start_time, end_time, element_name)
    DO UPDATE SET
        element_value = EXCLUDED.element_value,
        updated_at = NOW();
"""


def extract_1week_time_key(
    t_block: dict,
    logger=log,
) -> Optional[tuple[datetime.datetime, datetime.datetime]]:
    st_str = t_block.get("StartTime") or t_block.get("startTime")
    et_str = t_block.get("EndTime") or t_block.get("endTime")
    parsed_st = parse_taipei_datetime(st_str, logger)
    parsed_et = parse_taipei_datetime(et_str, logger)
    if not parsed_st or not parsed_et:
        return None
    return (parsed_st, parsed_et)


def update(
    client: Optional[WeatherClient] = None,
    db_connector: Optional[DatabaseConnector] = None,
    batch_size: int = 50000,
) -> int:
    return sync_township_forecast(
        data_ids=ONE_WEEK_DATA_IDS,
        upsert_sql=UPSERT_FORECAST_ONE_WEEK_SQL,
        extract_time_key=extract_1week_time_key,
        label="1週鄉鎮走勢預報",
        log=log,
        batch_size=batch_size,
        client=client,
        db_connector=db_connector,
    )


if __name__ == "__main__":
    update()
