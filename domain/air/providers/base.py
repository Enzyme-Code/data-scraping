import os
from typing import Any, Dict, List, Optional

from domain.core import Handler, NonRetryableError
from utils.date import to_iso_date


class AirBase(Handler):
    _DATE_KEY_HINTS = ("date", "time")

    def __init__(
        self,
        api_key: Optional[str] = None,
        debug: bool = False,
        max_retries: int = 3,
        retry_delay: float = 2,
        backoff_factor: float = 2.0,
    ):
        """Initialize the MOENV Air Quality Provider Client with optional API key injection."""
        super().__init__(
            debug=debug,
            max_retries=max_retries,
            retry_delay=retry_delay,
            backoff_factor=backoff_factor,
        )

        self.api_key = api_key or os.getenv("AIR_API_KEY")
        self.base_url = "https://data.moenv.gov.tw/api/v2"

    def _require_api_key(self) -> str:
        if not self.api_key:
            raise NonRetryableError("Missing MOENV API key (set AIR_API_KEY in environment)")
        return self.api_key

    def _extract_records(self, payload: Any) -> List[Dict[str, Any]]:
        """
        MOENV v2 endpoints may return either a bare list of records or an envelope
        dict containing a 'records' list depending on dataset/version.
        """
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict) and isinstance(payload.get("records"), list):
            return payload["records"]
        raise NonRetryableError(
            f"Unexpected MOENV API payload format: {str(payload)[:200]}"
        )

    def _fetch(
        self,
        data_id: str,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Execute a REST request against MOENV OpenData API v2."""
        url = f"{self.base_url}/{data_id}"
        params: Dict[str, Any] = {
            "api_key": self._require_api_key(),
            "format": "JSON",
        }
        if limit is not None:
            params["limit"] = limit
        if offset is not None:
            params["offset"] = offset

        response = self.session.get(url, params=params, timeout=15)
        response.raise_for_status()

        try:
            payload = response.json()
        except ValueError as exc:
            # MOENV returns HTTP 200 with plain text (e.g. 'api_key 不存在。') on auth errors.
            snippet = (getattr(response, "text", "") or "")[:200]
            raise NonRetryableError(
                f"MOENV API returned non-JSON response: {snippet}"
            ) from exc

        records = self._extract_records(payload)
        return self._normalize_dates(records)

    def _normalize_dates(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Auto-detect date/time-like fields by key name (e.g. monitordate, publishtime)
        and normalize the date portion to ISO (YYYY-MM-DD), preserving time-of-day.
        """
        for record in records:
            for key, value in record.items():
                if any(hint in key.lower() for hint in self._DATE_KEY_HINTS):
                    cleaned = to_iso_date(value)
                    if cleaned is not None:
                        record[key] = cleaned
        return records

    def _get_data(
        self,
        data_id: str,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch air quality datasets with exponential-backoff retry protection."""
        return self._retry(self._fetch, data_id, limit=limit, offset=offset)
