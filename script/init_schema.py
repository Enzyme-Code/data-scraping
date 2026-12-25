"""
Initialize PostgreSQL schemas and tables for weather & air quality pipelines.

Usage:
    python -m script.init_schema
    python -m script.init_schema --with-compat-views
"""

import argparse
from pathlib import Path
import sys
from typing import Optional, Sequence

from dotenv import load_dotenv

from storage import DatabaseConnector, DatabaseFactory, PostgreConfig
from utils.logger import set_log

log = set_log(project_name="script/init_schema")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_SQL_PATH = PROJECT_ROOT / "sql" / "schema.sql"
COMPAT_VIEWS_SQL_PATH = PROJECT_ROOT / "sql" / "compat_views.sql"


def run_init(
    with_compat_views: bool = False,
    db_connector: Optional[DatabaseConnector] = None,
    schema_path: Path = SCHEMA_SQL_PATH,
    compat_views_path: Path = COMPAT_VIEWS_SQL_PATH,
) -> list[Path]:
    load_dotenv()

    sql_files = [schema_path]
    if with_compat_views:
        sql_files.append(compat_views_path)

    for sql_file in sql_files:
        if not sql_file.is_file():
            raise FileNotFoundError(f"SQL schema file not found: {sql_file}")

    owns_db = db_connector is None
    active_db = db_connector or DatabaseFactory.get_connector(PostgreConfig.from_env())

    applied: list[Path] = []
    try:
        if owns_db:
            active_db.connect()

        for sql_file in sql_files:
            sql_text = sql_file.read_text(encoding="utf-8-sig")
            if not sql_text.strip():
                raise ValueError(f"SQL schema file is empty: {sql_file}")

            log.info(f"正在套用資料庫 Schema: {sql_file.name}")
            active_db.execute(sql_text)
            applied.append(sql_file)
            log.info(f"成功套用資料庫 Schema: {sql_file.name}")

        return applied
    finally:
        if owns_db:
            active_db.close()


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Initialize PostgreSQL schemas (`weather` and `air`) from SQL DDL files.",
    )
    parser.add_argument(
        "--with-compat-views",
        action="store_true",
        help="Also apply sql/compat_views.sql for legacy downstream consumers.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    try:
        run_init(with_compat_views=args.with_compat_views)
        return 0
    except Exception as exc:
        log.error(f"初始化資料庫 Schema 失敗: {exc}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
