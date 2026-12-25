import sys
from typing import Optional

from dotenv import load_dotenv

from domain.air.pipelines.general_air_pollution.update import DATA_ID, DEFAULT_LIMIT
from domain.air.providers.client import AirClient
from storage import DatabaseConnector, DatabaseFactory, PostgreConfig
from utils.logger import set_log
from utils.parsers import safe_float, safe_int

log = set_log(project_name="air/init_stations")

UPSERT_AIR_STATIONS_SQL = """
    INSERT INTO air.stations (site_id, county, sitename, longitude, latitude, is_active)
    VALUES (%s, %s, %s, %s, %s, TRUE)
    ON CONFLICT (site_id) DO UPDATE SET
        county = EXCLUDED.county,
        sitename = EXCLUDED.sitename,
        longitude = EXCLUDED.longitude,
        latitude = EXCLUDED.latitude,
        is_active = TRUE,
        updated_at = NOW();
"""


def run_init(
    client: Optional[AirClient] = None,
    db_connector: Optional[DatabaseConnector] = None,
) -> int:
    load_dotenv()
    log.info("開始執行空氣品質測站主檔初始化程序")

    owns_client = client is None
    owns_db = db_connector is None

    active_client = client or AirClient()
    active_db = db_connector or DatabaseFactory.get_connector(PostgreConfig.from_env())

    station_master: dict[int, tuple] = {}

    try:
        air_data = active_client.get_air_data(DATA_ID, limit=DEFAULT_LIMIT)
        for record in air_data:
            site_id = safe_int(record.get("siteid"))
            if site_id is None or site_id in station_master:
                continue

            county = record.get("county")
            sitename = record.get("sitename")
            if not county or not sitename:
                continue

            longitude = safe_float(record.get("longitude"))
            latitude = safe_float(record.get("latitude"))
            station_master[site_id] = (site_id, county, sitename, longitude, latitude)

        if not station_master:
            raise RuntimeError("未收集到任何測站主檔資訊，終止寫入。")

        if owns_db:
            active_db.connect()

        master_list = list(station_master.values())
        log.info(f"成功收集到 {len(master_list)} 筆空氣品質測站主檔，準備批次寫入...")
        active_db.executemany(UPSERT_AIR_STATIONS_SQL, master_list)
        log.info("空氣品質測站主檔初始化成功")
        return len(master_list)
    finally:
        if owns_client:
            active_client.close()
        if owns_db:
            active_db.close()


if __name__ == "__main__":
    try:
        run_init()
    except Exception:
        sys.exit(1)
