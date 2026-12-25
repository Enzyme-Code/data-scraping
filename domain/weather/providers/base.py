import os
from typing import Any, Dict, List, Optional, Tuple

from domain.core import Handler, NonRetryableError


class WeatherBase(Handler):
    def __init__(
        self,
        api_key: Optional[str] = None,
        debug: bool = False,
        max_retries: int = 3,
        retry_delay: float = 2,
        backoff_factor: float = 2.0,
    ):
        """Initialize the CWA Provider Client with optional API key injection."""
        super().__init__(
            debug=debug,
            max_retries=max_retries,
            retry_delay=retry_delay,
            backoff_factor=backoff_factor,
        )

        self.api_key = api_key or os.getenv("CWA_API_KEY") or os.getenv("WEATHER_API_KEY")
        self.rest_base_url = "https://opendata.cwa.gov.tw/api/v1/rest/datastore"
        self.file_base_url = "https://opendata.cwa.gov.tw/fileapi/v1/opendataapi"

    def _require_api_key(self) -> str:
        if not self.api_key:
            raise NonRetryableError("Missing CWA API key (set CWA_API_KEY in environment)")
        return self.api_key

    def _fetch_rest(
        self,
        data_id: str,
        location_name: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Execute a REST datastore request against CWA OpenData."""
        url = f"{self.rest_base_url}/{data_id}"
        params: Dict[str, Any] = {
            "Authorization": self._require_api_key(),
            "format": "JSON",
        }
        if location_name:
            params["locationName"] = location_name

        response = self.session.get(url, params=params, timeout=15)
        response.raise_for_status()
        return [response.json()]

    def _fetch_file(
        self,
        data_id: str,
        last_etag: Optional[str] = None,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """Execute file download with ETag (HTTP 304) caching."""
        url = f"{self.file_base_url}/{data_id}"
        params = {
            "Authorization": self._require_api_key(),
            "format": "JSON",
        }
        headers: Dict[str, str] = {}
        if last_etag:
            headers["If-None-Match"] = last_etag

        response = self.session.get(url, params=params, headers=headers, timeout=25)

        if response.status_code == 304:
            return [], last_etag

        response.raise_for_status()
        new_etag = response.headers.get("ETag")
        return [response.json()], new_etag

    def _fetch_history(
        self,
        data_id: str,
        station_id: str,
        start_date: str,
        end_date: str,
    ) -> List[Dict[str, Any]]:
        """Execute historical parameterized climate requests."""
        url = f"{self.rest_base_url}/{data_id}"
        params = {
            "Authorization": self._require_api_key(),
            "stationId": station_id,
            "start": start_date,
            "end": end_date,
            "format": "JSON",
        }
        response = self.session.get(url, params=params, timeout=20)
        response.raise_for_status()
        return [response.json()]

    def _get_rest_data(
        self,
        data_id: str,
        location_name: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        return self._retry(self._fetch_rest, data_id, location_name=location_name)

    def _get_file_data(
        self,
        data_id: str,
        last_etag: Optional[str] = None,
    ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        result = self._retry(self._fetch_file, data_id, last_etag)
        if result is None:
            return [], last_etag
        return result

    def _get_history_data(
        self,
        data_id: str,
        station_id: str,
        start_date: str,
        end_date: str,
    ) -> List[Dict[str, Any]]:
        return self._retry(self._fetch_history, data_id, station_id, start_date, end_date)
