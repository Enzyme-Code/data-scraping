from unittest.mock import MagicMock

import pytest

from storage import DatabaseFactory, PostgreConfig
from storage.postgres import PostgreSQLConnector


class TestPostgreConfig:
    def test_from_env_builds_config(self, monkeypatch):
        monkeypatch.setenv("PG_HOST", "db.local")
        monkeypatch.setenv("PG_PORT", "5433")
        monkeypatch.setenv("PG_USER", "admin")
        monkeypatch.setenv("PG_PASSWORD", "p@ss word'1")
        monkeypatch.setenv("DATABASE", "aeropulse")

        cfg = PostgreConfig.from_env()
        assert cfg.host == "db.local"
        assert cfg.port == 5433
        assert cfg.user == "admin"
        assert cfg.password == "p@ss word'1"
        assert cfg.database == "aeropulse"

    def test_from_env_uses_default_port_and_pg_database_fallback(self, monkeypatch):
        monkeypatch.setenv("PG_HOST", "localhost")
        monkeypatch.delenv("PG_PORT", raising=False)
        monkeypatch.setenv("PG_USER", "postgres")
        monkeypatch.delenv("DATABASE", raising=False)
        monkeypatch.setenv("PG_DATABASE", "weather_air")

        cfg = PostgreConfig.from_env()
        assert cfg.port == 5432
        assert cfg.database == "weather_air"

    def test_from_env_raises_when_required_vars_missing(self, monkeypatch):
        for var in ("PG_HOST", "PG_USER", "DATABASE", "PG_DATABASE"):
            monkeypatch.delenv(var, raising=False)

        with pytest.raises(ValueError, match="PG_HOST"):
            PostgreConfig.from_env()

    def test_from_env_raises_on_invalid_port(self, monkeypatch):
        monkeypatch.setenv("PG_HOST", "localhost")
        monkeypatch.setenv("PG_PORT", "not-a-number")
        monkeypatch.setenv("PG_USER", "postgres")
        monkeypatch.setenv("DATABASE", "aeropulse")

        with pytest.raises(ValueError, match="PG_PORT"):
            PostgreConfig.from_env()


class TestFactoryAndConnector:
    def test_factory_returns_postgres_connector(self):
        cfg = PostgreConfig("localhost", 5432, "u", "p", "db")
        conn = DatabaseFactory.get_connector(cfg)
        assert isinstance(conn, PostgreSQLConnector)

    def test_factory_rejects_unknown_config(self):
        with pytest.raises(ValueError, match="unsupported"):
            DatabaseFactory.get_connector({"host": "localhost"})

    def test_conninfo_safely_escapes_special_password_characters(self):
        cfg = PostgreConfig("localhost", 5432, "u", "pa'ss word", "db")
        conn = PostgreSQLConnector(cfg)
        assert "password='pa\\'ss word'" in conn._conninfo

    def test_context_manager_connects_and_closes(self, monkeypatch):
        cfg = PostgreConfig("localhost", 5432, "u", "p", "db")
        conn = PostgreSQLConnector(cfg)
        mock_pool = MagicMock()
        monkeypatch.setattr("storage.postgres.ConnectionPool", MagicMock(return_value=mock_pool))

        with conn as active:
            assert active is conn
            assert conn._pool is mock_pool

        mock_pool.close.assert_called_once()
        assert conn._pool is None
