"""
End-to-end availability check for:
1. PostgreSQL connection & dedicated `weather` / `air` schema tables
2. CWA OpenData REST endpoints (36h, sample 3-day, sample 1-week)
3. MOENV OpenData API v2 (`aqx_p_432`)

Usage:
    python -m script.check_availability
"""

import sys
from dotenv import load_dotenv

from domain.air.pipelines.general_air_pollution.update import DATA_ID as AIR_DATA_ID
from domain.air.providers.client import AirClient
from domain.weather.pipelines.config import FORECAST_36H_DATA_ID, ONE_WEEK_DATA_IDS, THREE_DAY_DATA_IDS
from domain.weather.pipelines.utils import get_locations, get_records_node
from domain.weather.providers.client import WeatherClient
from storage import DatabaseFactory, PostgreConfig
from utils.logger import set_log

log = set_log(project_name="script/check_availability")

EXPECTED_TABLES = (
    "weather.locations",
    "weather.forecast_36hour",
    "weather.forecast_three_days",
    "weather.forecast_one_week",
    "air.stations",
    "air.observations",
)


def check_database() -> bool:
    try:
        cfg = PostgreConfig.from_env()
        with DatabaseFactory.get_connector(cfg) as db:
            if not db.is_healthy():
                log.error("[DB] Health check failed")
                return False

            log.info(f"[DB] Connected to {cfg.host}:{cfg.port}/{cfg.database}")
            all_present = True
            for table in EXPECTED_TABLES:
                rows = db.execute("SELECT to_regclass(%s) AS reg;", (table,))
                exists = bool(rows and rows[0].get("reg"))
                if not exists:
                    log.error(f"[DB] Missing table: {table}")
                    all_present = False
                else:
                    count_rows = db.execute(f"SELECT COUNT(*) AS cnt FROM {table};")
                    cnt = count_rows[0]["cnt"] if count_rows else 0
                    log.info(f"[DB] {table}: OK ({cnt} rows)")
            return all_present
    except Exception as exc:
        log.error(f"[DB] Check failed: {exc}")
        return False


def check_cwa() -> bool:
    sample_county = "臺北市"
    try:
        with WeatherClient() as client:
            raw_36 = client.get_rest_data(FORECAST_36H_DATA_ID)
            locs_36 = raw_36[0].get("records", {}).get("location", [])
            log.info(f"[CWA] {FORECAST_36H_DATA_ID} (36h): OK ({len(locs_36)} counties)")

            raw_3d = client.get_rest_data(THREE_DAY_DATA_IDS[sample_county])
            locs_3d = get_locations(get_records_node(raw_3d))
            log.info(f"[CWA] {THREE_DAY_DATA_IDS[sample_county]} (3d {sample_county}): OK ({len(locs_3d)} townships)")

            raw_1w = client.get_rest_data(ONE_WEEK_DATA_IDS[sample_county])
            locs_1w = get_locations(get_records_node(raw_1w))
            log.info(f"[CWA] {ONE_WEEK_DATA_IDS[sample_county]} (1w {sample_county}): OK ({len(locs_1w)} townships)")
            return bool(locs_36 and locs_3d and locs_1w)
    except Exception as exc:
        log.error(f"[CWA] Check failed: {exc}")
        return False


def check_moenv() -> bool:
    try:
        with AirClient() as client:
            records = client.get_air_data(AIR_DATA_ID, limit=1000)
            sample_time = records[0].get("publishtime") if records else None
            log.info(f"[MOENV] {AIR_DATA_ID}: OK ({len(records)} records, sample publishtime={sample_time})")
            return len(records) > 0
    except Exception as exc:
        log.error(f"[MOENV] Check failed: {exc}")
        return False


def main() -> int:
    load_dotenv()
    results = {
        "database": check_database(),
        "cwa_api": check_cwa(),
        "moenv_api": check_moenv(),
    }
    log.info(f"Availability summary: {results}")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
