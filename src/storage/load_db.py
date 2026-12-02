"""Chargement de la base Postgre : ne reçoit que la sortie de cleaning.py.

Les tables doivent déjà exister
Le remplissage se fait en seule transaction : si une étape échoue, rien n'est écrit.
Pour un rechargement complet, recréer le schéma avant.
"""

import time
from pathlib import Path

import pandas as pd
import psycopg

from src import config, schema
from src.storage import create_db, db_connection
from src.config import UNKNOWN_AISLE
from src.utils import aisle_code, append_duration, display_path

TABLES = ["aisles", "brands", "categories", "products", "nutrients", "product_categories"]

PRODUCT_COLUMNS = [
    "code", "product_name", "brand_id", "aisle_code", "food_groups_tag_2", "main_category", "ingredients_text", "allergens",
    "serving_size", "nova_group", "nutriscore_score", "nutriscore_grade", "grade_not_applicable",
    "completeness", "last_modified_t",
]
NUTRIENT_COLUMNS = [
    "code", "energy_kcal_100g", "energy_kj_100g", "fat_100g", "saturated_fat_100g", "carbohydrates_100g",
    "sugars_100g", "fiber_100g", "proteins_100g", "salt_100g", "sodium_100g",
    "fruits_vegetables_legumes_100g", "saturated_fat_100g_missing", "energy_kcal_100g_missing",
]
# Colonnes entières de la base : un décimal comme 12.0 serait refusé par COPY
INTEGER_COLUMNS = ["brand_id", "nova_group", "nutriscore_score", "last_modified_t"]

# Requêtes de contrôle rejouées après chaque chargement
CONTROLS = {
    "produits sans catégorie": """
        SELECT count(*) FROM products p
        WHERE NOT EXISTS (SELECT 1 FROM product_categories pc WHERE pc.code = p.code)""",
    "top marques": """
        SELECT b.name, count(*) FROM products p JOIN brands b USING (brand_id)
        GROUP BY b.name ORDER BY count(*) DESC, b.name LIMIT 10""",
    "complétude Nutri-Score par rayon (%)": """
        SELECT aisle_code, count(*), round(100.0 * count(nutriscore_grade) / count(*), 1)
        FROM products GROUP BY aisle_code ORDER BY count(*) DESC, aisle_code""",
    "codes en double": "SELECT count(*) - count(DISTINCT code) FROM products",
}


def aisle_label(tag: str) -> str:
    """formatage de libellé d'un rayon : "en:fruits-and-vegetables" devient "Fruits and vegetables"."""
    text = tag.split(":", 1)[-1].replace("-", " ").strip()
    return text[:1].upper() + text[1:]


def check_input(df: pd.DataFrame) -> None:
    """Lève une ValueError si "code" n'est pas unique, puis valide le DataFrame avec le schéma pandera."""
    duplicated = df.loc[df["code"].duplicated(), "code"]
    if not duplicated.empty:
        raise ValueError(
            f"{len(duplicated)} code(s) en double : dédupliquer avant le chargement "
            f"(exemples : {list(duplicated.head(5))})"
        )
    schema.validate(df)


def _rows(frame: pd.DataFrame):
    """Lignes du DataFrame en tuples Python, les valeurs manquantes devenant None, donc NULL en base."""
    return frame.astype(object).where(frame.notna(), None).itertuples(index=False, name=None)


def _copy(conn: psycopg.Connection, table: str, columns: list[str], rows) -> None:
    """Insère des lignes avec COPY plus rapide qu'un INSERT par ligne."""
    with conn.cursor() as cursor, cursor.copy(f"COPY {table} ({', '.join(columns)}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row(row)


def _insert_and_get_ids(conn: psycopg.Connection, table: str, key: str, id_column: str, values) -> dict:
    """Insère les valeurs distinctes dans une table à identifiant généré, puis renvoie {valeur: identifiant}."""
    _copy(conn, table, [key], [(value,) for value in values])
    return dict(conn.execute(f"SELECT {key}, {id_column} FROM {table}").fetchall())


def count_rows(conn: psycopg.Connection) -> dict[str, int]:
    """Nombres de lignes de chaque table."""
    return {table: conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in TABLES}


def controls(conn: psycopg.Connection) -> dict[str, list[tuple]]:
    """Rejoues les requêtes de contrôle : {nom du contrôle: lignes résultat}."""
    results = {"volumétrie par table": list(count_rows(conn).items())}
    for name, query in CONTROLS.items():
        results[name] = conn.execute(query).fetchall()
    return results


def load(df: pd.DataFrame, conn: psycopg.Connection) -> dict[str, int]:
    """Charge le df nettoyé dans les tables existantes, renvoie le nombre de lignes par table."""
    check_input(df)

    aisle = aisle_code(df["food_groups_tag_1"])
    tags = df["categories_tags"].explode().dropna()

    with conn.transaction():
        # tables de références
        aisle_rows = [(tag, aisle_label(tag)) for tag in aisle.unique() if tag != UNKNOWN_AISLE]
        _copy(conn, "aisles", ["aisle_code", "label"], aisle_rows)
        brand_ids = _insert_and_get_ids(conn, "brands", "name", "brand_id", df["brands"].dropna().unique())
        category_ids = _insert_and_get_ids(conn, "categories", "tag", "category_id", tags.unique())

        # produits
        products = df.reindex(columns=PRODUCT_COLUMNS)   # une colonne descriptive absente devient NULL
        products["brand_id"] = df["brands"].map(brand_ids)
        products["aisle_code"] = aisle
        products[INTEGER_COLUMNS] = products[INTEGER_COLUMNS].astype("Int64")
        _copy(conn, "products", PRODUCT_COLUMNS, _rows(products))

        # nutriment et lien produit/catégorie
        _copy(conn, "nutrients", NUTRIENT_COLUMNS, _rows(df[NUTRIENT_COLUMNS]))
        links = df[["code", "categories_tags"]].explode("categories_tags").dropna(subset=["categories_tags"])
        links["position"] = links.groupby("code").cumcount() + 1   # rang du tag dans la liste d'origine
        links["category_id"] = links["categories_tags"].map(category_ids)
        links = links.drop_duplicates(["code", "category_id"])
        _copy(conn, "product_categories", ["code", "category_id", "position"],
              _rows(links[["code", "category_id", "position"]]))

    return count_rows(conn)


def rebuild_database(clean_path: Path, conf: dict | None = None, durations_path: Path | None = None) -> dict:
    """Recrée le schéma, charge le nettoyé écrit et rejoue les contrôles du chargement ; renvoie tables et contrôles.

    Rechargement complet : la base créée si elle manque, le schéma recréé (tables vides), puis le chargement en une
    transaction (load()). Lit le nettoyé sur disque : la base part du même fichier que le Parquet.
    """
    source_label = display_path(clean_path)
    df = pd.read_parquet(clean_path)

    name = (conf or db_connection.settings())["database"]
    started = time.perf_counter()
    created = create_db.create_database_if_missing(conf)
    with db_connection.connect(conf) as conn:
        create_db.create_schema(conn)
        append_duration(config.STEP_DB_SCHEMA, time.perf_counter() - started, None, source_label, durations_path)
        print(f"      Base \"{name}\" : {'créée' if created else 'déjà existante'}, schéma recréé")

        started = time.perf_counter()
        tables = load(df, conn)
        append_duration(config.STEP_DB_LOAD, time.perf_counter() - started, tables["products"], source_label,
                        durations_path)
        print("      Chargement, lignes par table :")
        for table, count in tables.items():
            print(f"        {table} : {count}")

        results = controls(conn)
        print("      Contrôles du chargement :")
        for control, rows in results.items():
            if control != "volumétrie par table":   # déjà affichée ci-dessus
                print(f"        {control} : {rows}")
    return {"tables": tables, "controls": results}
