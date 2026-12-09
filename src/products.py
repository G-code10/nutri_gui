"""Recherche d'un produit dans la base PostgreSQL, partagée par l'assistant et par l'API.

Une seule fonction pour les deux : le même produit donne la même fiche, quel que soit celui qui la demande.
"""

import pandas as pd
import psycopg
from psycopg.rows import dict_row

# Nom du nutriment dans la fiche rendue : colonne de la table nutrients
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


def search_product(conn: psycopg.Connection, nom: str | None = None, code: str | None = None, limite: int = 3) -> dict:
    """Cherche un produit par code-barres exact ou par nom, et dit si le résultat est sûr, ambigu ou introuvable."""
    # Les arguments peuvent venir du modèle : on les vérifie avant toute requête
    if not nom and not code:
        return {"erreur": "il faut au moins un nom ou un code-barres"}
    if not isinstance(limite, int) or not 1 <= limite <= 5:
        return {"erreur": "limite doit être un entier de 1 à 5"}

    if code:   # le code prime sur le nom
        where = "p.code = %s"
        value = str(code)
    else:      # nom ou partie du nom, sans tenir compte de la casse ni des accents
        where = "unaccent(lower(p.product_name)) LIKE unaccent(lower(%s))"
        value = f"%{nom}%"   # les % de LIKE sont ajoutés ici, en Python, pour que la valeur reste un paramètre

    # Chaque %s est remplacé par psycopg lui-même : la valeur reste une donnée, jamais du code SQL
    source = f"FROM products p JOIN nutrients n ON n.code = p.code WHERE {where}"
    columns = ", ".join(["p.code", "p.product_name", "p.nutriscore_grade", *NUTRIENTS.values()])
    with conn.cursor(row_factory=dict_row) as cur:   # dict_row : chaque ligne arrive en dictionnaire, comme make_fiche l'attend
        total = cur.execute(f"SELECT count(*) AS total {source}", [value]).fetchone()["total"]
        rows = cur.execute(
            f"SELECT {columns} {source} ORDER BY p.completeness DESC NULLS LAST LIMIT %s", [value, limite]
        ).fetchall()

    fiches = []
    for row in rows:
        fiches.append(make_fiche(row))

    if total == 0:
        statut = "introuvable"
    elif total == 1:
        statut = "ok"
    else:
        statut = "ambigu"
    return {"statut": statut, "total": total, "produits": fiches}
