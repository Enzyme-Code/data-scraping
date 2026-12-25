from typing import Optional

from dotenv import load_dotenv

from domain.air.providers.client import AirClient
from storage import DatabaseConnector, DatabaseFactory, PostgreConfig
from utils.date import parse_taipei_datetime
from utils.logger import set_log
from utils.parsers import row_get, safe_float, safe_int

log = set_log(project_name="air/observations")

DATA_ID = "aqx_p_432"
DEFAULT_LIMIT = 1000

FIELD_TO_COLUMN = {
    "pm2.5": "pm2_5",
    "pm2.5_avg": "pm2_5_avg",
}

TEXT_COLUMNS = {"pollutant", "status"}
INT_COLUMNS = {"aqi", "pm10"}

VALUE_COLUMNS = [
    "aqi",
    "pollutant",
    "status",
    "so2",
    "co",
    "o3",
    "o3_8hr",
    "pm10",
    "pm2_5",
    "no2",
    "nox",
    "no",
    "wind_speed",
    "wind_direc",
    "co_8hr",
    "pm2_5_avg",
    "pm10_avg",
    "so2_avg",
]

_COLUMNS_SQL = ", ".join(["site_id", "publish_time"] + VALUE_COLUMNS)
_PLACEHOLDERS_SQL = ", ".join(["%s"] * (2 + len(VALUE_COLUMNS)))
_UPDATE_SQL = ", ".join(f"{column} = EXCLUDED.{column}" for column in VALUE_COLUMNS)
_EXISTING_COLS_SQL = ", ".join(f"t.{column}" for column in VALUE_COLUMNS)
_EXCLUDED_COLS_SQL = ", ".join(f"EXCLUDED.{column}" for column in VALUE_COLUMNS)

UPSERT_OBSERVATIONS_SQL = f"""
    INSERT INTO air.observations AS t ({_COLUMNS_SQL})
    VALUES ({_PLACEHOLDERS_SQL})
    ON CONFLICT (site_id, publish_time) DO UPDATE SET
        {_UPDATE_SQL},
        updated_at = NOW()
    WHERE ({_EXISTING_COLS_SQL}) IS DISTINCT FROM ({_EXCLUDED_COLS_SQL});
"""


def normalize_record(record: dict) -> dict:
    normalized = dict(record)
    for api_key, column in FIELD_TO_COLUMN.items():
        if api_key in normalized:
            normalized[column] = normalized.pop(api_key)
    return normalized


def load_active_station_ids(db_connector: DatabaseConnector) -> set[int]:
    rows = db_connector.execute(
        "SELECT site_id FROM air.stations WHERE is_active = TRUE;"
    )
    station_ids: set[int] = set()
    for row in rows:
        site_id = safe_int(row_get(row, "site_id", 0))
        if site_id is not None:
            station_ids.add(site_id)
    return station_ids


def parse_observation_records(
    air_data: list[dict],
    active_station_ids: set[int],
) -> list[tuple]:
    valid_records: list[tuple] = []

    for record in air_data:
        sitename = record.get("sitename")
        site_id = safe_int(record.get("siteid"))
        if site_id is None or site_id not in active_station_ids:
            log.warning(f"測站未登錄於 air.stations 或缺少 siteid: sitename={sitename}, siteid={record.get('siteid')}")
            continue

        normalized = normalize_record(record)
        publish_time = parse_taipei_datetime(normalized.get("publishtime"), log)
        if publish_time is None:
            log.warning(f"測站資料缺少有效 publishtime: sitename={sitename}, site_id={site_id}")
            continue

        row: list = [site_id, publish_time]
        for column in VALUE_COLUMNS:
            value = normalized.get(column)
            if column in TEXT_COLUMNS:
                cleaned = value.strip() if isinstance(value, str) else value
                row.append(cleaned or None)
            elif column in INT_COLUMNS:
                row.append(safe_int(value))
            else:
                row.append(safe_float(value))

        valid_records.append(tuple(row))

    return valid_records


def update(
    client: Optional[AirClient] = None,
    db_connector: Optional[DatabaseConnector] = None,
) -> int:
    load_dotenv()
    log.info("開始執行空氣品質即時測站資料同步排程")

    owns_client = client is None
    owns_db = db_connector is None

    active_client = client or AirClient()
    active_db = db_connector or DatabaseFactory.get_connector(PostgreConfig.from_env())

    try:
        air_data = active_client.get_air_data(DATA_ID, limit=DEFAULT_LIMIT)

        if owns_db:
            active_db.connect()

        active_station_ids = load_active_station_ids(active_db)
        valid_records = parse_observation_records(air_data, active_station_ids)

        if not valid_records:
            log.warning("沒有可寫入的空氣品質資料")
            return 0

        active_db.executemany(UPSERT_OBSERVATIONS_SQL, valid_records)
        log.info(f"成功同步 {len(valid_records)} 筆空氣品質即時資料")
        return len(valid_records)
    except Exception as e:
        log.error(f"同步空氣品質資料失敗: {e}", exc_info=True)
        raise
    finally:
        if owns_client:
            active_client.close()
        if owns_db:
            active_db.close()


if __name__ == "__main__":
    update()
