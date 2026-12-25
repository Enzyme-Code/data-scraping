import datetime
from typing import Optional

from domain.weather.pipelines.config import THREE_DAY_DATA_IDS
from domain.weather.pipelines.township_sync import sync_township_forecast
from domain.weather.providers.client import WeatherClient
from storage import DatabaseConnector
from utils.date import parse_taipei_datetime
from utils.logger import set_log

log = set_log(project_name="weather/forecast_3day")

UPSERT_FORECAST_THREE_DAYS_SQL = """
    INSERT INTO weather.forecast_three_days (
        location_id,
        data_time,
        element_name,
        element_value
    )
    VALUES (%s, %s, %s, %s)
    ON CONFLICT (location_id, data_time, element_name)
    DO UPDATE SET
        element_value = EXCLUDED.element_value,
        updated_at = NOW();
"""


def extract_3day_time_key(
    t_block: dict,
    logger=log,
) -> Optional[tuple[datetime.datetime]]:
    """
    3天預報部分 element 使用 DataTime，部分使用 StartTime / EndTime；
    統一以 DataTime 優先、否則取 StartTime 作為 data_time。
    """
    dt_str = (
        t_block.get("DataTime")
        or t_block.get("dataTime")
        or t_block.get("StartTime")
        or t_block.get("startTime")
    )
    parsed = parse_taipei_datetime(dt_str, logger)
    return (parsed,) if parsed else None


def update(
    client: Optional[WeatherClient] = None,
    db_connector: Optional[DatabaseConnector] = None,
    batch_size: int = 50000,
) -> int:
    return sync_township_forecast(
        data_ids=THREE_DAY_DATA_IDS,
        upsert_sql=UPSERT_FORECAST_THREE_DAYS_SQL,
        extract_time_key=extract_3day_time_key,
        label="3天鄉鎮逐時預報",
        log=log,
        batch_size=batch_size,
        client=client,
        db_connector=db_connector,
    )


if __name__ == "__main__":
    update()
