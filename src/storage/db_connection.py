"""Connexion à la bdd, partagée par tous les modules qui lisent ou écrivent dans la base.

La connexion part du CONF que db.env remplace si précisé.
"""

import os

import psycopg
from dotenv import load_dotenv

from src import config

ENV_PATH = config.ROOT / "db.env"

CONF = {
    "database": "nutriscope",
    "user": "postgres",
    "host": "localhost",
    "port": 5432,
    "debug": False,
}

# Variables de db.env
ENV_VARIABLES = {
    "POSTGRES_DB": "database",
    "POSTGRES_USER": "user",
    "POSTGRES_HOST": "host",
    "POSTGRES_PORT": "port",
    "POSTGRES_PASSWORD": "password",
}


def settings() -> dict:
    """CONF complétée par db.env"""
    load_dotenv(ENV_PATH)   # sans effet si le fichier n'existe pas ; ne remplace pas une variable déjà définie
    conf = dict(CONF)
    for variable, key in ENV_VARIABLES.items():
        value = os.environ.get(variable)
        if value:   # variable absente ou vide : on garde la valeur de CONF
            conf[key] = int(value) if key == "port" else value
    return conf


def connection_params(conf: dict | None = None) -> dict:
    """Paramètres de connexion, sans l'ouvrir, utile a benchmark."""
    params = dict(settings() if conf is None else conf)
    params.pop("debug", None)                       # réglage de l'application, inconnu de psycopg
    params["dbname"] = params.pop("database")       # psycopg nomme cette clé "dbname"
    return params


def connect(conf: dict | None = None) -> psycopg.Connection:
    """Ouvre la connexion, chaque requête est validé directement grace a autocommit.
    """
    return psycopg.connect(**connection_params(conf), autocommit=True)
