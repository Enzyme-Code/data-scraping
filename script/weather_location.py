import sys
from typing import Optional

from dotenv import load_dotenv

from domain.weather.pipelines.config import ONE_WEEK_DATA_IDS
from domain.weather.pipelines.utils import get_locations, get_records_node
from domain.weather.providers.client import WeatherClient
from storage import DatabaseConnector, DatabaseFactory, PostgreConfig
from utils.logger import set_log
from utils.parsers import safe_float

log = set_log(project_name="weather/init_locations")

UPSERT_WEATHER_LOCATIONS_SQL = """
    INSERT INTO weather.locations (geocode, county_name, township_name, longitude, latitude)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (geocode) DO UPDATE SET
        county_name = EXCLUDED.county_name,
        township_name = EXCLUDED.township_name,
        longitude = EXCLUDED.longitude,
        latitude = EXCLUDED.latitude,
        updated_at = NOW();
"""


def run_init(
    client: Optional[WeatherClient] = None,
    db_connector: Optional[DatabaseConnector] = None,
) -> int:
    load_dotenv()
    log.info("開始執行全台鄉鎮市地理主檔初始化程序")

    owns_client = client is None
    owns_db = db_connector is None

    active_client = client or WeatherClient()
    active_db = db_connector or DatabaseFactory.get_connector(PostgreConfig.from_env())

    location_master: dict[str, tuple] = {}
    failed_counties: list[str] = []

    try:
        for county_label, data_id in ONE_WEEK_DATA_IDS.items():
            log.info(f"正在下載鄉鎮地理主檔: county={county_label}, data_id={data_id}")
            try:
                raw_response = active_client.get_rest_data(data_id=data_id)
                records_node = get_records_node(raw_response)
                locations_groups = records_node.get("Locations") or records_node.get("locations") or []
                if not locations_groups or not locations_groups[0]:
                    continue

                dataset = locations_groups[0]
                county_name = dataset.get("LocationsName") or dataset.get("locationsName") or county_label
                location_array = get_locations(records_node)

                for loc in location_array:
                    township_name = loc.get("LocationName") or loc.get("locationName")
                    geocode = loc.get("Geocode") or loc.get("geocode")
                    lat = safe_float(loc.get("Latitude") or loc.get("latitude"))
                    lon = safe_float(loc.get("Longitude") or loc.get("longitude"))

                    if geocode and geocode not in location_master:
                        location_master[geocode] = (geocode, county_name, township_name, lon, lat)
            except Exception as err:
                failed_counties.append(f"{county_label}({data_id})")
                log.error(f"下載或解析地理主檔失敗 (county={county_label}, data_id={data_id}): {err}")

        if not location_master:
            raise RuntimeError("未收集到任何鄉鎮地理資訊，終止寫入。")

        if owns_db:
            active_db.connect()

        master_list = list(location_master.values())
        log.info(f"成功收集到 {len(master_list)} 筆全台鄉鎮地理主檔，準備批次寫入...")
        active_db.executemany(UPSERT_WEATHER_LOCATIONS_SQL, master_list)
        log.info("全台鄉鎮市地理主檔初始化成功")

        if failed_counties:
            raise RuntimeError(
                f"有 {len(failed_counties)} 個縣市地理主檔下載失敗: {', '.join(failed_counties)}"
            )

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
