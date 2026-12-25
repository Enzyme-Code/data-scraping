from typing import Optional

from dotenv import load_dotenv

from storage import DatabaseConnector, DatabaseFactory, PostgreConfig
from utils.logger import set_log

log = set_log(project_name="air/purge_job")

PURGE_OBSERVATIONS_SQL = (
    "DELETE FROM air.observations "
    "WHERE publish_time < date_trunc('hour', NOW()) - INTERVAL '1 hour';"
)


def purge_expired_data(db_connector: Optional[DatabaseConnector] = None) -> None:
    load_dotenv()
    log.info("啟動過期空氣品質數據清理任務")

    owns_db = db_connector is None
    active_db = db_connector or DatabaseFactory.get_connector(PostgreConfig.from_env())

    try:
        if owns_db:
            active_db.connect()

        active_db.execute(PURGE_OBSERVATIONS_SQL)
        log.info("air.observations 過期即時測站資料清理完畢")
    except Exception as e:
        log.error(f"執行空氣品質過期資料清理任務時發生異常: {e}", exc_info=True)
        raise
    finally:
        if owns_db:
            active_db.close()


if __name__ == "__main__":
    purge_expired_data()
