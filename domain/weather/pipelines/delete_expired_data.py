from typing import Optional

from dotenv import load_dotenv

from storage import DatabaseConnector, DatabaseFactory, PostgreConfig
from utils.logger import set_log

log = set_log(project_name="weather/purge_job")

PURGE_QUERIES = (
    (
        "forecast_36hour",
        "DELETE FROM weather.forecast_36hour WHERE end_time < NOW() - INTERVAL '1 hour';",
    ),
    (
        "forecast_three_days",
        "DELETE FROM weather.forecast_three_days WHERE data_time < NOW() - INTERVAL '1 hour';",
    ),
    (
        "forecast_one_week",
        "DELETE FROM weather.forecast_one_week WHERE end_time < NOW() - INTERVAL '1 hour';",
    ),
)


def purge_expired_data(db_connector: Optional[DatabaseConnector] = None) -> None:
    load_dotenv()
    log.info("啟動過期天氣預報數據清理任務")

    owns_db = db_connector is None
    active_db = db_connector or DatabaseFactory.get_connector(PostgreConfig.from_env())

    try:
        if owns_db:
            active_db.connect()

        for table_label, query in PURGE_QUERIES:
            active_db.execute(query)
            log.info(f"{table_label} 過期資料清理完畢")

        log.info("過期天氣預報數據清理完畢")
    except Exception as e:
        log.error(f"執行天氣過期資料清理任務時發生異常: {e}", exc_info=True)
        raise
    finally:
        if owns_db:
            active_db.close()


if __name__ == "__main__":
    purge_expired_data()
