"""Fiches produits en Markdown, écrites depuis le parquet nettoyé pour être vectorisées par le RAG.

Le RAG cherche dans du texte, pas dans des colonnes : chaque produit devient une fiche lisible.
Lancement à la main, quand le parquet nettoyé change : python -m src.rag.product_cards
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pandas as pd

from src import config
from src.utils import find_input

TEMPLATE_PATH = config.ROOT / "docs" / "template" / "product_card_light.md"
CARD_DIR = config.DATA_DIR / "product_card"
SAMPLE_SIZE = 1000   # échantillon : la vectorisation de tout le catalogue n'est pas encore mesurée
SEED = 42            # même tirage à chaque lancement


def card_columns(template: str) -> list[str]:
    """Les colonnes à lire sont celles du modèle de fiche, pour n'avoir qu'un seul endroit à modifier."""
    return re.findall(r"\{(\w+)\}", template)   # "{fat_100g}" donne "fat_100g"


def clean_value(value) -> str:
    """Une valeur manquante devient "non renseigné", jamais 0, pour que l'assistant ne l'invente pas."""
    if pd.isna(value):
        return "non renseigné"
    if isinstance(value, str):
        return value.removeprefix("en:")   # "en:sugary-snacks" donne "sugary-snacks"
    return f"{value:g}"                    # 18.200001 donne "18.2", 345.0 donne "345"


def make_card(row: dict, template: str, columns: list[str]) -> str:
    """Remplit le modèle de fiche avec les valeurs d'un produit."""
    values = {}
    for column in columns:
        values[column] = clean_value(row[column])
    return template.format(**values)


def sample_products(clean_path: Path, columns: list[str], size: int = SAMPLE_SIZE) -> pd.DataFrame:
    """Tire les produits qui ont un nom et un Nutri-Score, les seuls utiles pour une fiche."""
    # Le filtre est dans la sous-requête : sinon DuckDB tire l'échantillon avant de filtrer et il en reste moins
    query = f"""
        SELECT * FROM (
            SELECT code, {", ".join(columns)}
            FROM '{clean_path.as_posix()}'
            WHERE product_name IS NOT NULL AND nutriscore_grade IS NOT NULL
        )
        USING SAMPLE reservoir({size} ROWS) REPEATABLE ({SEED})
    """
    return duckdb.sql(query).df()


# Catalogue entier, à utiliser à la place de sample_products quand on voudra indexer tous les produits.
# Mesurer d'abord la durée de vectorisation sur l'échantillon : environ 30 s pour 1000 fiches dans le notebook.
# def all_products(clean_path: Path, columns: list[str]) -> pd.DataFrame:
#     """Tous les produits qui ont un nom et un Nutri-Score, sans tirage."""
#     query = f"""
#         SELECT code, {", ".join(columns)}
#         FROM '{clean_path.as_posix()}'
#         WHERE product_name IS NOT NULL AND nutriscore_grade IS NOT NULL
#     """
#     return duckdb.sql(query).df()


def write_cards(products: pd.DataFrame, template: str, columns: list[str], card_dir: Path = CARD_DIR) -> int:
    """Écrit une fiche par produit, nommée par son code-barres, après avoir vidé le dossier."""
    # On vide le dossier : il doit contenir exactement l'échantillon, pas les fiches d'un tirage précédent
    card_dir.mkdir(parents=True, exist_ok=True)
    for old_card in card_dir.glob("*.md"):
        old_card.unlink()

    for row in products.to_dict("records"):   # une ligne devient un dictionnaire {colonne: valeur}
        card_path = card_dir / f"{row['code']}.md"
        card_path.write_text(make_card(row, template, columns), encoding="utf-8")
    return len(products)


def update_cards(products: pd.DataFrame, template: str, columns: list[str], card_dir: Path = CARD_DIR) -> dict:
    """Mise à jour : ne réécrit que les fiches nouvelles ou modifiées, et supprime celles des produits disparus."""
    card_dir.mkdir(parents=True, exist_ok=True)
    existing_codes = set()
    for card_path in card_dir.glob("*.md"):
        existing_codes.add(card_path.stem)

    changes = {"added": [], "modified": [], "removed": []}
    new_codes = set()
    for row in products.to_dict("records"):
        code = row["code"]
        new_codes.add(code)
        card_path = card_dir / f"{code}.md"
        card = make_card(row, template, columns)
        if code not in existing_codes:
            card_path.write_text(card, encoding="utf-8")
            changes["added"].append(code)
        elif card_path.read_text(encoding="utf-8") != card:   # même produit, valeurs changées
            card_path.write_text(card, encoding="utf-8")
            changes["modified"].append(code)

    for code in existing_codes - new_codes:   # fiches dont le produit n'est plus dans le parquet
        (card_dir / f"{code}.md").unlink()
        changes["removed"].append(code)
    return changes


def main() -> None:
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    columns = card_columns(template)
    clean_path = find_input(config.CLEAN_DIR, config.CLEAN_PREFIX, ".parquet")
    products = sample_products(clean_path, columns)
    # products = all_products(clean_path, columns)   # catalogue entier, voir all_products
    count = write_cards(products, template, columns)
    print(f"{count} fiches écrites dans {CARD_DIR} depuis {clean_path.name}")


if __name__ == "__main__":
    main()
