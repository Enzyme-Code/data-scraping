from typing import Any, Optional, Sequence

from storage import DatabaseConnector
from utils.parsers import row_get

# Explicit primary value keys for CWA F-D0047 elements whose ElementValue dicts
# contain multiple keys (e.g. Weather + WeatherCode, UVIndex + UVExposureLevel).
_PREFERRED_VALUE_KEYS: dict[str, tuple[str, ...]] = {
    "溫度": ("Temperature", "value"),
    "平均溫度": ("Temperature", "value"),
    "最高溫度": ("MaxTemperature", "value"),
    "最低溫度": ("MinTemperature", "value"),
    "體感溫度": ("ApparentTemperature", "value"),
    "最高體感溫度": ("MaxApparentTemperature", "value"),
    "最低體感溫度": ("MinApparentTemperature", "value"),
    "露點溫度": ("DewPoint", "value"),
    "平均露點溫度": ("DewPoint", "value"),
    "相對濕度": ("RelativeHumidity", "value"),
    "平均相對濕度": ("RelativeHumidity", "value"),
    "3小時降雨機率": ("ProbabilityOfPrecipitation", "value"),
    "12小時降雨機率": ("ProbabilityOfPrecipitation", "value"),
    "風向": ("WindDirection", "value"),
    "風速": ("WindSpeed", "value"),
    "天氣現象": ("Weather", "value"),
    "天氣預報綜合描述": ("WeatherDescription", "value"),
    "舒適度指數": ("ComfortIndex", "value"),
    "最大舒適度指數": ("MaxComfortIndex", "value"),
    "最小舒適度指數": ("MinComfortIndex", "value"),
    "紫外線指數": ("UVIndex", "value"),
}


def get_records_node(raw_response: Any) -> dict:
    if not raw_response:
        return {}

    if isinstance(raw_response, list):
        first_item = raw_response[0] if raw_response else {}
        if isinstance(first_item, dict):
            return first_item.get("records", {}) or {}
        return {}

    if isinstance(raw_response, dict):
        return raw_response.get("records", {}) or {}

    return {}


def get_locations(records_node: dict) -> list[dict]:
    locations_list = records_node.get("Locations") or records_node.get("locations") or []
    if not locations_list:
        return []

    first_group = locations_list[0] or {}
    return first_group.get("Location") or first_group.get("location") or []


def get_weather_elements(loc: dict) -> list[dict]:
    return loc.get("WeatherElement") or loc.get("weatherElement") or []


def get_time_blocks(element: dict) -> list[dict]:
    return element.get("Time") or element.get("time") or []


def get_element_value(
    t_block: dict,
    element_name: Optional[str] = None,
) -> Optional[str]:
    values = t_block.get("ElementValue") or t_block.get("elementValue") or []
    if not values:
        return None

    first_value = values[0]

    if isinstance(first_value, dict):
        if element_name and element_name in _PREFERRED_VALUE_KEYS:
            for preferred_key in _PREFERRED_VALUE_KEYS[element_name]:
                if preferred_key in first_value and first_value[preferred_key] is not None:
                    return str(first_value[preferred_key])

        for value in first_value.values():
            if value is not None:
                return str(value)
        return None

    if first_value is not None:
        return str(first_value)

    return None


def build_location_map(db_connector: DatabaseConnector) -> dict[str, int]:
    """Load geocode -> weather.locations.id mapping."""
    geo_rows = db_connector.execute(
        "SELECT id, geocode FROM weather.locations;"
    )
    return {
        row_get(row, "geocode", 1): row_get(row, "id", 0)
        for row in geo_rows
        if row_get(row, "geocode", 1)
    }


def write_in_batches(
    db_connector: DatabaseConnector,
    query: str,
    records: Sequence[Sequence[Any]],
    batch_size: int = 50000,
    log=None,
    label: str = "",
) -> int:
    """Write parameterized rows in batches via db_connector.executemany."""
    total_records = len(records)
    if total_records == 0:
        if log:
            log.info(f"沒有可寫入的{label}資料")
        return 0

    if log:
        log.info(f"開始寫入{label}資料: total_records={total_records}")

    for i in range(0, total_records, batch_size):
        chunk = records[i:i + batch_size]
        end_idx = min(i + batch_size, total_records)

        if log:
            log.info(
                f"正在寫入{label}資料: {end_idx}/{total_records} "
                f"({(end_idx / total_records) * 100:.1f}%)"
            )

        db_connector.executemany(query, chunk)

    if log:
        log.info(f"成功同步 {total_records} 筆{label}資料")

    return total_records
