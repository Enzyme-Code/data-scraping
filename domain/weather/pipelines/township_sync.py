import datetime
from typing import Callable, Optional

from dotenv import load_dotenv

from domain.weather.pipelines.utils import (
    build_location_map,
    get_element_value,
    get_locations,
    get_records_node,
    get_time_blocks,
    get_weather_elements,
    write_in_batches,
)
from domain.weather.providers.client import WeatherClient
from storage import DatabaseConnector, DatabaseFactory, PostgreConfig

TimeKeyExtractor = Callable[[dict, object], Optional[tuple[datetime.datetime, ...]]]


def fetch_and_normalize_township_records(
    client: WeatherClient,
    geocode_to_id: dict[str, int],
    data_ids: dict[str, str],
    extract_time_key: TimeKeyExtractor,
    label: str,
    log,
) -> tuple[list[tuple], list[str]]:
    """
    Fetch and deduplicate township weather forecast records across counties.

    Returns (records, failed_counties) where each record tuple has shape:
        (location_id, *time_fields, element_name, element_value)
    """
    record_map: dict[tuple, str] = {}
    failed_counties: list[str] = []

    total_parsed_count = 0
    total_skipped_count = 0

    for county_name, data_id in data_ids.items():
        try:
            log.info(f"開始下載{label}: county={county_name}, data_id={data_id}")

            raw_response = client.get_rest_data(data_id=data_id)
            records_node = get_records_node(raw_response)
            locations = get_locations(records_node)

            if not locations:
                log.warning(f"CWA response 無 Location: county={county_name}, data_id={data_id}")
                continue

            county_parsed = 0
            county_skipped = 0

            for loc in locations:
                geocode = loc.get("Geocode") or loc.get("geocode")
                location_id = geocode_to_id.get(geocode)

                if not location_id:
                    county_skipped += 1
                    log.warning(
                        f"weather.locations 找不到 geocode: "
                        f"county={county_name}, data_id={data_id}, geocode={geocode}"
                    )
                    continue

                for element in get_weather_elements(loc):
                    elem_name = element.get("ElementName") or element.get("elementName")
                    if not elem_name:
                        county_skipped += 1
                        log.warning(
                            f"WeatherElement 無 ElementName: "
                            f"county={county_name}, data_id={data_id}, geocode={geocode}"
                        )
                        continue

                    for t_block in get_time_blocks(element):
                        time_key = extract_time_key(t_block, log)
                        if not time_key:
                            county_skipped += 1
                            log.warning(
                                f"{label}時間解析失敗: "
                                f"county={county_name}, data_id={data_id}, "
                                f"geocode={geocode}, elem_name={elem_name}"
                            )
                            continue

                        actual_value = get_element_value(t_block, element_name=elem_name)
                        if actual_value is None:
                            county_skipped += 1
                            log.warning(
                                f"{label} ElementValue 為空: "
                                f"county={county_name}, data_id={data_id}, "
                                f"geocode={geocode}, elem_name={elem_name}, time={time_key}"
                            )
                            continue

                        key = (location_id, *time_key, elem_name)
                        record_map[key] = actual_value
                        county_parsed += 1

            total_parsed_count += county_parsed
            total_skipped_count += county_skipped

            log.info(
                f"完成解析{label}: county={county_name}, "
                f"parsed={county_parsed}, skipped={county_skipped}, "
                f"目前去重後總筆數={len(record_map)}"
            )

        except Exception as api_err:
            failed_counties.append(f"{county_name}({data_id})")
            log.error(
                f"下載或解析 county={county_name}, data_id={data_id} 異常: {api_err}",
                exc_info=True,
            )

    records = [(*key, element_value) for key, element_value in record_map.items()]
    log.info(
        f"{label}資料整理完成: parsed={total_parsed_count}, "
        f"skipped={total_skipped_count}, deduped={len(records)}, "
        f"failed_counties={len(failed_counties)}"
    )

    return records, failed_counties


def sync_township_forecast(
    data_ids: dict[str, str],
    upsert_sql: str,
    extract_time_key: TimeKeyExtractor,
    label: str,
    log,
    batch_size: int = 50000,
    client: Optional[WeatherClient] = None,
    db_connector: Optional[DatabaseConnector] = None,
) -> int:
    """
    End-to-end orchestration for syncing township-level forecasts (3-day / 1-week).
    Writes all successfully fetched records first, then raises RuntimeError if any
    county datasets failed so callers / job schedulers surface partial failures.
    """
    load_dotenv()
    log.info(f"開始執行{label}同步排程")

    owns_client = client is None
    owns_db = db_connector is None

    active_client = client or WeatherClient()
    active_db = db_connector or DatabaseFactory.get_connector(PostgreConfig.from_env())

    try:
        if owns_db:
            active_db.connect()

        geocode_to_id = build_location_map(active_db)
        log.info(f"weather.locations 載入完成: locations={len(geocode_to_id)}")

        records, failed_counties = fetch_and_normalize_township_records(
            client=active_client,
            geocode_to_id=geocode_to_id,
            data_ids=data_ids,
            extract_time_key=extract_time_key,
            label=label,
            log=log,
        )

        written = write_in_batches(
            db_connector=active_db,
            query=upsert_sql,
            records=records,
            batch_size=batch_size,
            log=log,
            label=label,
        )

        if failed_counties:
            raise RuntimeError(
                f"{label}有 {len(failed_counties)}/{len(data_ids)} 個縣市下載失敗: "
                f"{', '.join(failed_counties)}"
            )

        return written
    finally:
        if owns_client:
            active_client.close()
        if owns_db:
            active_db.close()
        log.info(f"{label}同步排程結束")
