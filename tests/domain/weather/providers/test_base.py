from unittest.mock import MagicMock

import pytest

from domain.core import NonRetryableError
from domain.weather.providers.base import WeatherBase
from domain.weather.providers.client import WeatherClient


@pytest.fixture(autouse=True)
def no_real_env(monkeypatch):
    monkeypatch.delenv("CWA_API_KEY", raising=False)
    monkeypatch.delenv("WEATHER_API_KEY", raising=False)


class TestWeatherBaseInit:
    def test_forwards_retry_args_correctly_without_positional_shift(self):
        base = WeatherBase(api_key="k", max_retries=5, retry_delay=1, backoff_factor=1.5)
        assert base.debug is False
        assert base.max_retries == 5
        assert base.retry_delay == 1
        assert base.backoff_factor == 1.5

    def test_prefers_cwa_api_key_and_falls_back_to_weather_api_key(self, monkeypatch):
        monkeypatch.setenv("WEATHER_API_KEY", "legacy-key")
        assert WeatherBase().api_key == "legacy-key"

        monkeypatch.setenv("CWA_API_KEY", "cwa-key")
        assert WeatherBase().api_key == "cwa-key"

        assert WeatherBase(api_key="explicit").api_key == "explicit"


class TestWeatherBaseFetch:
    def test_raises_non_retryable_when_api_key_missing(self):
        base = WeatherBase()
        with pytest.raises(NonRetryableError, match="CWA_API_KEY"):
            base._fetch_rest("F-C0032-001")

    def test_fetch_rest_builds_url_and_params(self, monkeypatch):
        base = WeatherBase(api_key="k")
        response = MagicMock()
        response.json.return_value = {"records": {}}
        mock_get = MagicMock(return_value=response)
        monkeypatch.setattr(base.session, "get", mock_get)

        result = base._fetch_rest("F-C0032-001", location_name="臺北市")

        mock_get.assert_called_once_with(
            "https://opendata.cwa.gov.tw/api/v1/rest/datastore/F-C0032-001",
            params={"Authorization": "k", "format": "JSON", "locationName": "臺北市"},
            timeout=15,
        )
        assert result == [{"records": {}}]

    def test_fetch_file_verifies_ssl_and_handles_304(self, monkeypatch):
        base = WeatherBase(api_key="k")
        response = MagicMock(status_code=304)
        mock_get = MagicMock(return_value=response)
        monkeypatch.setattr(base.session, "get", mock_get)

        data, etag = base._fetch_file("F-D0047-061", last_etag="etag-1")

        _, kwargs = mock_get.call_args
        assert "verify" not in kwargs
        assert kwargs["headers"] == {"If-None-Match": "etag-1"}
        assert data == []
        assert etag == "etag-1"


def test_weather_client_delegates_to_get_rest_data(monkeypatch):
    client = WeatherClient(api_key="k")
    mock_get = MagicMock(return_value=[{"records": {}}])
    monkeypatch.setattr(client, "_get_rest_data", mock_get)

    res = client.get_rest_data("F-C0032-001", location_name="臺北市")
    mock_get.assert_called_once_with(data_id="F-C0032-001", location_name="臺北市")
    assert res == [{"records": {}}]
