from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Sequence


class DatabaseConnector(ABC):
    def __init__(self, config: Any):
        self.config = config

    @abstractmethod
    def connect(self) -> None:
        """Initialize database connection and/or connection pool."""
        pass

    @abstractmethod
    def execute(
        self,
        query: str,
        params: Optional[Sequence[Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Execute a single SQL query and return fetched rows (if any)."""
        pass

    @abstractmethod
    def executemany(
        self,
        query: str,
        params_seq: Sequence[Sequence[Any]],
    ) -> int:
        """Execute the same parameterized SQL statement for a batch of rows."""
        pass

    @abstractmethod
    def close(self) -> None:
        """Close connection or pool to release resources."""
        pass

    @abstractmethod
    def is_healthy(self) -> bool:
        """Check whether the database connection is alive."""
        pass

    def __enter__(self) -> "DatabaseConnector":
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()
