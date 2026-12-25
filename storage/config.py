import os
from dataclasses import dataclass


@dataclass(frozen=True)
class PostgreConfig:
    host: str
    port: int
    user: str
    password: str
    database: str
    # connection pool settings
    min_size: int = 1
    max_size: int = 10
    timeout: float = 30.0
    max_idle: float = 300.0

    @classmethod
    def from_env(cls) -> "PostgreConfig":
        """Build a PostgreConfig from environment variables."""
        host = os.getenv("PG_HOST")
        port_raw = os.getenv("PG_PORT", "5432")
        user = os.getenv("PG_USER")
        password = os.getenv("PG_PASSWORD", "")
        database = os.getenv("DATABASE") or os.getenv("PG_DATABASE")

        missing = [
            name
            for name, value in (
                ("PG_HOST", host),
                ("PG_USER", user),
                ("DATABASE", database),
            )
            if not value
        ]
        if missing:
            raise ValueError(f"Missing required database environment variables: {', '.join(missing)}")

        try:
            port = int(port_raw)
        except ValueError as exc:
            raise ValueError(f"Invalid PG_PORT value: {port_raw!r}") from exc

        return cls(
            host=host,
            port=port,
            user=user,
            password=password,
            database=database,
        )
