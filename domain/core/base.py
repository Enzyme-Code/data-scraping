import logging
import time
from typing import Any, Callable, TypeVar

import requests

T = TypeVar("T")

_logger = logging.getLogger(__name__)


class NonRetryableError(Exception):
    """Raised when an error is permanent (e.g. invalid API key, HTTP 4xx) and should not be retried."""


class Base:
    def __init__(
        self,
        debug: bool = False,
        max_retries: int = 3,
        retry_delay: float = 2,
        backoff_factor: float = 2.0,
    ):
        """Initialize retry configuration and reusable HTTP session."""
        self.debug = debug
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.backoff_factor = backoff_factor
        self._session: requests.Session | None = None

    @property
    def session(self) -> requests.Session:
        if self._session is None:
            self._session = requests.Session()
        return self._session

    def close(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def _debug(self, msg: str) -> None:
        if self.debug:
            _logger.debug(msg)

    @staticmethod
    def _is_non_retryable(exc: Exception) -> bool:
        if isinstance(exc, NonRetryableError):
            return True
        if isinstance(exc, requests.HTTPError) and exc.response is not None:
            status = exc.response.status_code
            # Retry 429 Too Many Requests & 5xx server errors; fail fast on other 4xx client/auth errors.
            return 400 <= status < 500 and status != 429
        return False

    def _retry(self, func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        """Generic retry engine with exponential backoff."""
        retries = 0
        delay = self.retry_delay

        while retries <= self.max_retries:
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if self._is_non_retryable(e):
                    raise

                retries += 1
                if retries > self.max_retries:
                    raise

                self._debug(f"Attempt {retries} failed. Retrying in {delay}s... Error: {e}")
                time.sleep(delay)
                delay *= self.backoff_factor

        raise RuntimeError("Retry loop exited unexpectedly")
