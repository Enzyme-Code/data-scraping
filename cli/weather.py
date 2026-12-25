import sys
from dotenv import load_dotenv

from domain.weather.pipelines.delete_expired_data import purge_expired_data
from domain.weather.pipelines.general_36hour.update import update as update_36
from domain.weather.pipelines.one_week.update import update as update_one_week
from domain.weather.pipelines.three_days.update import update as update_three_day
from domain.weather.providers.client import WeatherClient
from storage import DatabaseFactory, PostgreConfig
from utils.logger import set_log

log = set_log(project_name="cli/weather")


def run() -> None:
    load_dotenv()
    errors: list[tuple[str, Exception]] = []

    with WeatherClient() as client, DatabaseFactory.get_connector(PostgreConfig.from_env()) as db:
        steps = [
            ("forecast_36hour", lambda: update_36(client=client, db_connector=db)),
            ("forecast_three_days", lambda: update_three_day(client=client, db_connector=db)),
            ("forecast_one_week", lambda: update_one_week(client=client, db_connector=db)),
            ("purge_expired_data", lambda: purge_expired_data(db_connector=db)),
        ]

        for name, step in steps:
            try:
                step()
            except Exception as exc:
                log.error(f"Weather CLI step '{name}' failed: {exc}", exc_info=True)
                errors.append((name, exc))

    if errors:
        failed_names = ", ".join(name for name, _ in errors)
        raise RuntimeError(f"Weather CLI finished with failed steps: {failed_names}")


if __name__ == "__main__":
    try:
        run()
    except Exception:
        sys.exit(1)
