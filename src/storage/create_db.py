"""Création de la base PostgreSQL et de ses tables, à part du chargement.

create_database_if_missing crée la base si elle manque, create_schema recrée les tables depuis sql/create_db.sql.
Attention : create_schema supprime les tables existantes, la base repart vide.
Lancement seul : python -m src.storage.create_db
"""

import psycopg
from psycopg import sql

from src import config
from src.storage import db_connection, load_db

SQL_PATH = config.ROOT / "sql" / "create_db.sql"
ADMIN_DATABASE = "postgres"   # base qui existe toujours : on s'y connecte pour créer les autres


def create_database_if_missing(conf: dict | None = None) -> bool:
    """Crée la base de "conf", ou celle de db.env par défaut, si elle manque. Renvoie True si elle vient d'être créée."""
    conf = dict(db_connection.settings() if conf is None else conf)
    name = conf["database"]
    with db_connection.connect({**conf, "database": ADMIN_DATABASE}) as admin:
        if admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone():
            return False
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))   # hors transaction : autocommit
        return True


def create_schema(conn: psycopg.Connection) -> None:
    """Recrée les tables, contraintes et index dans UNE transaction : tout est créé, ou rien."""
    with conn.transaction():
        conn.execute(SQL_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    created = create_database_if_missing()
    print(f"Base \"{db_connection.settings()['database']}\" :", "créée" if created else "déjà existante")
    with db_connection.connect() as connection:
        create_schema(connection)
    print("Schéma créé :", ", ".join(load_db.TABLES))