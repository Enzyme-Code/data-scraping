from typing import Optional

from dotenv import load_dotenv

from domain.weather.pipelines.config import FORECAST_36H_DATA_ID
from domain.weather.pipelines.utils import write_in_batches
from domain.weather.providers.client import WeatherClient
from storage import DatabaseConnector, DatabaseFactory, PostgreConfig
from utils.date import parse_taipei_datetime
from utils.logger import set_log
from utils.parsers import safe_int

log = set_log(project_name="weather/forecast_36h")

UPSERT_FORECAST_36HOUR_SQL = """
    INSERT INTO weather.forecast_36hour (
        county_name,
        start_time,
        end_time,
        wx_text,
        pop,
        min_temp,
        max_temp,
        ci_text,
        weather_description
    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (county_name, start_time)
    DO UPDATE SET
        end_time = EXCLUDED.end_time,
        wx_text = EXCLUDED.wx_text,
        pop = EXCLUDED.pop,
        min_temp = EXCLUDED.min_temp,
        max_temp = EXCLUDED.max_temp,
        ci_text = EXCLUDED.ci_text,
        weather_description = EXCLUDED.weather_description,
        updated_at = NOW();
"""


def _format_weather_description(data: dict) -> str:
    wx_text = data.get("wx_text") or "未知天氣"
    pop = data.get("pop")
    min_temp = data.get("min_temp")
    max_temp = data.get("max_temp")
    ci_text = data.get("ci_text") or "舒適"

    pop_text = f"{pop}%" if pop is not None else "未知"
    if min_temp is not None and max_temp is not None:
        temp_text = f"攝氏 {min_temp} 至 {max_temp} 度"
    else:
        temp_text = "未知"

    return f"{wx_text}。降雨機率 {pop_text}。溫度{temp_text}。體感{ci_text}。"


def parse_36hour_records(locations: list[dict]) -> list[tuple]:
    valid_records: list[tuple] = []

    for loc_data in locations:
        city_name = loc_data.get("locationName")
        if not city_name:
            continue

        time_slots: dict[tuple[str, str], dict] = {}
        for element in loc_data.get("weatherElement", []):
            elem_name = element.get("elementName")
            for t_block in element.get("time", []):
                st = t_block.get("startTime")
                et = t_block.get("endTime")
                if not st or not et:
                    continue

                slot_key = (st, et)
                slot = time_slots.setdefault(slot_key, {})

                param = t_block.get("parameter", {}) or {}
                p_name = param.get("parameterName")

                if elem_name == "Wx":
                    slot["wx_text"] = p_name
                elif elem_name == "CI":
                    slot["ci_text"] = p_name
                elif elem_name == "PoP":
                    slot["pop"] = safe_int(p_name)
                elif elem_name == "MinT":
                    slot["min_temp"] = safe_int(p_name)
                elif elem_name == "MaxT":
                    slot["max_temp"] = safe_int(p_name)

        for (st_str, et_str), data in time_slots.items():
            parsed_st = parse_taipei_datetime(st_str, log)
            parsed_et = parse_taipei_datetime(et_str, log)
            if not parsed_st or not parsed_et:
                continue

            desc = _format_weather_description(data)
            valid_records.append((
                city_name,
                parsed_st,
                parsed_et,
                data.get("wx_text"),
                data.get("pop"),
                data.get("min_temp"),
                data.get("max_temp"),
                data.get("ci_text"),
                desc,
            ))

    return valid_records


def update(
    client: Optional[WeatherClient] = None,
    db_connector: Optional[DatabaseConnector] = None,
) -> int:
    load_dotenv()
    log.info("開始執行36小時天氣預報同步排程")

    owns_client = client is None
    owns_db = db_connector is None

    active_client = client or WeatherClient()
    active_db = db_connector or DatabaseFactory.get_connector(PostgreConfig.from_env())

    try:
        raw_response = active_client.get_rest_data(data_id=FORECAST_36H_DATA_ID)
        locations = raw_response[0]["records"]["location"]
        valid_records = parse_36hour_records(locations)

        if owns_db:
            active_db.connect()

        return write_in_batches(
            db_connector=active_db,
            query=UPSERT_FORECAST_36HOUR_SQL,
            records=valid_records,
            log=log,
            label="36小時縣市預報",
        )
    except Exception as e:
        log.error(f"36小時天氣預報同步失敗: {e}", exc_info=True)
        raise
    finally:
        if owns_client:
            active_client.close()
        if owns_db:
            active_db.close()


if __name__ == "__main__":
    update()
