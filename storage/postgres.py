from typing import Any, Dict, List, Optional, Sequence

from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from utils.logger import set_log

from .base import DatabaseConnector
from .config import PostgreConfig

log = set_log(project_name="storage/postgres")


class PostgreSQLConnector(DatabaseConnector):
    def __init__(self, config: PostgreConfig):
        super().__init__(config)
        self._pool: Optional[ConnectionPool] = None
        self._conninfo = make_conninfo(
            host=config.host,
            port=config.port,
            user=config.user,
            password=config.password,
            dbname=config.database,
        )

    def connect(self) -> None:
        """Initialize connection pool."""
        if self._pool is None:
            try:
                self._pool = ConnectionPool(
                    conninfo=self._conninfo,
                    min_size=self.config.min_size,
                    max_size=self.config.max_size,
                    timeout=self.config.timeout,
                    max_idle=self.config.max_idle,
                    open=True,
                )
            except Exception as e:
                log.error(f"Failed to create PostgreSQL connection pool: {e}", exc_info=True)
                raise

    def execute(
        self,
        query: str,
        params: Optional[Sequence[Any]] = None,
    ) -> List[Dict[str, Any]]:
        if self._pool is None:
            self.connect()

        try:
            with self._pool.connection() as conn:
                with conn.cursor(row_factory=dict_row) as cur:
                    cur.execute(query, params)

                    if cur.description:
                        return cur.fetchall()

                    return []
        except Exception as e:
            log.error(f"Failed to execute SQL: {query} | error: {e}", exc_info=True)
            raise

    def executemany(
        self,
        query: str,
        params_seq: Sequence[Sequence[Any]],
    ) -> int:
        """Execute a parameterized SQL statement across a batch of rows."""
        if self._pool is None:
            self.connect()

        if not params_seq:
            return 0

        try:
            with self._pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.executemany(query, params_seq)
                    return cur.rowcount
        except Exception as e:
            log.error(f"Failed to executemany SQL: {query} | error: {e}", exc_info=True)
            raise

    def close(self) -> None:
        if self._pool:
            self._pool.close()
            self._pool = None

    def is_healthy(self) -> bool:
        """Check if database connection pool is alive."""
        if self._pool is None:
            return False

        try:
            self.execute("SELECT 1")
            return True
        except Exception:
            return False
