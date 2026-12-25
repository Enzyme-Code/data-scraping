import sys
from dotenv import load_dotenv

from domain.air.pipelines.delete_expired_data import purge_expired_data
from domain.air.pipelines.general_air_pollution.update import update
from domain.air.providers.client import AirClient
from storage import DatabaseFactory, PostgreConfig
from utils.logger import set_log

log = set_log(project_name="cli/air")


def run() -> None:
    load_dotenv()
    errors: list[tuple[str, Exception]] = []

    with AirClient() as client, DatabaseFactory.get_connector(PostgreConfig.from_env()) as db:
        steps = [
            ("air_observations", lambda: update(client=client, db_connector=db)),
            ("purge_expired_data", lambda: purge_expired_data(db_connector=db)),
        ]

        for name, step in steps:
            try:
                step()
            except Exception as exc:
                log.error(f"Air CLI step '{name}' failed: {exc}", exc_info=True)
                errors.append((name, exc))

    if errors:
        failed_names = ", ".join(name for name, _ in errors)
        raise RuntimeError(f"Air CLI finished with failed steps: {failed_names}")


if __name__ == "__main__":
    try:
        run()
    except Exception:
        sys.exit(1)
