"""Recherche d'un produit dans le parquet nettoyé, partagée par l'assistant et par l'API.

Une seule fonction pour les deux : le même produit donne la même fiche, quel que soit celui qui la demande.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

# Nom du nutriment dans la fiche rendue : colonne du parquet nettoyé
NUTRIENTS = {
    "kcal": "energy_kcal_100g",
    "lipides": "fat_100g",
    "satures": "saturated_fat_100g",
    "sucres": "sugars_100g",
    "sel": "salt_100g",
    "fibres": "fiber_100g",
    "proteines": "proteins_100g",
}


def to_value(value) -> float | None:
    """Une valeur manquante devient None, jamais 0, pour que l'assistant ne l'invente pas."""
    if pd.isna(value):
        return None
    return round(float(value), 2)


def make_fiche(row: dict) -> dict:
    """Fiche d'un produit au format du contrat de l'outil chercher_produit."""
    nutriments = {}
    for key, column in NUTRIENTS.items():
        nutriments[key] = to_value(row[column])
    grade = None if pd.isna(row["nutriscore_grade"]) else row["nutriscore_grade"].upper()
    incomplete = grade is None or None in nutriments.values()
    return {
        "code": row["code"],
        "nom": row["product_name"],
        "nutriscore": grade,
        "nutriments": nutriments,
        "donnees_incompletes": incomplete,
    }


def search_product(clean_path: Path, nom: str | None = None, code: str | None = None, limite: int = 3) -> dict:
    """Cherche un produit par code-barres exact ou par nom, et dit si le résultat est sûr, ambigu ou introuvable."""
    # Les arguments peuvent venir du modèle : on les vérifie avant toute requête
    if not nom and not code:
        return {"erreur": "il faut au moins un nom ou un code-barres"}
    if not isinstance(limite, int) or not 1 <= limite <= 5:
        return {"erreur": "limite doit être un entier de 1 à 5"}

    if code:   # le code prime sur le nom
        where = "code = ?"
        params = [str(code)]
    else:      # nom ou partie du nom, sans tenir compte de la casse ni des accents
        where = "strip_accents(lower(product_name)) LIKE '%' || strip_accents(lower(?)) || '%'"
        params = [nom]

    # Le "?" est remplacé par DuckDB lui-même : la valeur reste une donnée, jamais du code SQL
    source = f"FROM '{clean_path.as_posix()}' WHERE {where}"
    total = duckdb.execute(f"SELECT count(*) {source}", params).fetchone()[0]
    columns = ", ".join(["code", "product_name", "nutriscore_grade", *NUTRIENTS.values()])
    rows = duckdb.execute(
        f"SELECT {columns} {source} ORDER BY completeness DESC NULLS LAST LIMIT {limite}", params
    ).df()

    fiches = []
    for row in rows.to_dict("records"):
        fiches.append(make_fiche(row))

    if total == 0:
        statut = "introuvable"
    elif total == 1:
        statut = "ok"
    else:
        statut = "ambigu"
    return {"statut": statut, "total": total, "produits": fiches}
