"""Tests de la connexion PostgreSQL (src/storage/db_connection.py) : lecture de db.env et paramètres de psycopg, sans base."""

import os

import psycopg
import pytest

from src.storage import db_connection


@pytest.fixture
def isolated_env(monkeypatch, tmp_path):
    """Ni db.env réel ni variables POSTGRES_* : le test ne dépend pas de ta machine."""
    monkeypatch.setattr(db_connection, "ENV_PATH", tmp_path / "db.env")
    # Copie jetable de l'environnement : ce que le test y écrit disparaît avec lui
    copy = {k: v for k, v in os.environ.items() if k not in db_connection.ENV_VARIABLES}
    monkeypatch.setattr(os, "environ", copy)
    return tmp_path / "db.env"


def test_settings_without_env_file_uses_conf(isolated_env):
    assert db_connection.settings() == db_connection.CONF


def test_settings_reads_database_and_password_from_env_file(isolated_env):
    isolated_env.write_text("POSTGRES_DB=autre_base\nPOSTGRES_PASSWORD=secret\n", encoding="utf-8")
    settings = db_connection.settings()
    assert settings["database"] == "autre_base"
    assert settings["password"] == "secret"
    assert settings["user"] == "postgres"   # le reste vient de CONF


def test_settings_optional_variables_override_conf(isolated_env):
    isolated_env.write_text("POSTGRES_USER=moi\nPOSTGRES_HOST=db\nPOSTGRES_PORT=5433\n", encoding="utf-8")
    settings = db_connection.settings()
    assert (settings["user"], settings["host"], settings["port"]) == ("moi", "db", 5433)   # port en entier


def test_settings_ignores_commented_lines(isolated_env):
    isolated_env.write_text("# POSTGRES_HOST=db\nPOSTGRES_DB=autre_base\n", encoding="utf-8")
    assert db_connection.settings()["host"] == "localhost"


def test_connection_params_translate_conf_for_psycopg():
    params = db_connection.connection_params({"database": "base", "user": "moi", "debug": True})
    assert params == {"dbname": "base", "user": "moi"}


def test_connect_translates_conf_for_psycopg(isolated_env, monkeypatch):
    received = {}
    monkeypatch.setattr(psycopg, "connect", lambda **kwargs: received.update(kwargs))
    db_connection.connect()
    assert received == {"dbname": "nutriscope", "user": "postgres", "host": "localhost", "port": 5432,
                        "autocommit": True}   # « database » devient « dbname », « debug » est retiré
