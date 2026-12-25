import logging
from unittest.mock import MagicMock

import pytest
import requests

from domain.core import Handler, NonRetryableError


def test_defaults():
    handler = Handler()
    assert handler.debug is False
    assert handler.max_retries == 3
    assert handler.retry_delay == 2
    assert handler.backoff_factor == 2.0


def test_debug_logs_when_enabled(caplog):
    handler = Handler(debug=True)
    with caplog.at_level(logging.DEBUG, logger="domain.core.base"):
        handler._debug("hello")
    assert "hello" in caplog.text


def test_debug_silent_when_disabled(caplog):
    handler = Handler(debug=False)
    with caplog.at_level(logging.DEBUG, logger="domain.core.base"):
        handler._debug("hello")
    assert caplog.text == ""


def test_retry_succeeds_on_first_attempt():
    handler = Handler()
    calls = []

    def func():
        calls.append(1)
        return "ok"

    assert handler._retry(func) == "ok"
    assert len(calls) == 1


def test_retry_recovers_after_transient_failures(monkeypatch):
    handler = Handler(max_retries=3, retry_delay=1, backoff_factor=2.0)
    sleeps = []
    monkeypatch.setattr("domain.core.base.time.sleep", lambda seconds: sleeps.append(seconds))

    attempts = {"count": 0}

    def func():
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise ValueError("transient")
        return "recovered"

    assert handler._retry(func) == "recovered"
    assert attempts["count"] == 3
    assert sleeps == [1, 2]


def test_retry_raises_after_exhausting_max_retries(monkeypatch):
    handler = Handler(max_retries=2, retry_delay=1, backoff_factor=2.0)
    monkeypatch.setattr("domain.core.base.time.sleep", lambda seconds: None)

    attempts = {"count": 0}

    def func():
        attempts["count"] += 1
        raise ValueError("permanent failure")

    with pytest.raises(ValueError, match="permanent failure"):
        handler._retry(func)

    assert attempts["count"] == 3


def test_retry_does_not_retry_non_retryable_error(monkeypatch):
    handler = Handler(max_retries=3, retry_delay=1)
    monkeypatch.setattr("domain.core.base.time.sleep", lambda seconds: None)

    attempts = {"count": 0}

    def func():
        attempts["count"] += 1
        raise NonRetryableError("bad api key")

    with pytest.raises(NonRetryableError, match="bad api key"):
        handler._retry(func)

    assert attempts["count"] == 1


def test_retry_does_not_retry_http_401_but_retries_http_503(monkeypatch):
    handler = Handler(max_retries=2, retry_delay=0)
    monkeypatch.setattr("domain.core.base.time.sleep", lambda seconds: None)

    resp_401 = MagicMock(status_code=401)
    err_401 = requests.HTTPError("401", response=resp_401)
    calls_401 = {"count": 0}

    def fail_401():
        calls_401["count"] += 1
        raise err_401

    with pytest.raises(requests.HTTPError):
        handler._retry(fail_401)
    assert calls_401["count"] == 1

    resp_503 = MagicMock(status_code=503)
    err_503 = requests.HTTPError("503", response=resp_503)
    calls_503 = {"count": 0}

    def flaky_503():
        calls_503["count"] += 1
        if calls_503["count"] < 2:
            raise err_503
        return "ok"

    assert handler._retry(flaky_503) == "ok"
    assert calls_503["count"] == 2


def test_retry_passes_args_and_kwargs_through():
    handler = Handler()

    def func(a, b, c=None):
        return a, b, c

    assert handler._retry(func, 1, 2, c=3) == (1, 2, 3)


def test_context_manager_closes_session():
    with Handler() as handler:
        sess = handler.session
        assert handler._session is sess
    assert handler._session is None
