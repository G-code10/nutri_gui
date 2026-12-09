"""Recherche d'un produit dans la base PostgreSQL, partagée par l'assistant et par l'API.

Une seule fonction pour les deux : le même produit donne la même fiche, quel que soit celui qui la demande.
"""

import psycopg
from psycopg.rows import dict_row

# Les 9 nutriments du contrat de l'API et du scanner, dans l'ordre de l'étiquette, mêmes noms que dans la table nutrients
NUTRIENTS = [
    "energy_kj_100g",
    "energy_kcal_100g",
    "fat_100g",
    "saturated_fat_100g",
    "carbohydrates_100g",
    "sugars_100g",
    "fiber_100g",
    "proteins_100g",
    "salt_100g",
]


def to_value(value) -> float | None:
    """Une valeur manquante devient None, jamais 0, pour que l'assistant ne l'invente pas."""
    if value is None:
        return None
    return round(float(value), 2)


def make_product(row: dict) -> dict:
    """Fiche d'un produit au format du schéma "Product" de l'API, la même pour l'assistant."""
    nutrients = {}
    for column in NUTRIENTS:
        nutrients[column] = to_value(row[column])
    grade = row["nutriscore_grade"]
    if grade is not None:
        grade = grade.upper()
    incomplete = grade is None or None in nutrients.values()
    return {
        "code": row["code"],
        "product_name": row["product_name"],
        "brand": row["brand"],
        "nutriscore_grade": grade,
        "nutriscore_score": row["nutriscore_score"],
        "nutrients": nutrients,
        "incomplete_data": incomplete,
    }


def search_product(conn: psycopg.Connection, name: str | None = None, code: str | None = None, limit: int = 3) -> dict:
    """Cherche un produit par code-barres exact ou par nom, et dit si le résultat est sûr, ambigu ou introuvable."""
    # Les arguments peuvent venir du modèle : on les vérifie avant toute requête
    if not name and not code:
        return {"error": "il faut au moins un nom ou un code-barres"}
    if not isinstance(limit, int) or not 1 <= limit <= 5:
        return {"error": "limit doit être un entier de 1 à 5"}

    if code:   # le code prime sur le nom
        where = "p.code = %s"
        value = str(code)
    else:      # nom ou partie du nom, sans tenir compte de la casse ni des accents
        where = "unaccent(lower(p.product_name)) LIKE unaccent(lower(%s))"
        value = f"%{name}%"   # les % de LIKE sont ajoutés ici, en Python, pour que la valeur reste un paramètre

    # Chaque %s est remplacé par psycopg lui-même : la valeur reste une donnée, jamais du code SQL
    # LEFT JOIN : un produit sans marque ou sans nutriments reste trouvé, avec None à la place
    source = (
        "FROM products p"
        " LEFT JOIN brands b ON b.brand_id = p.brand_id"
        " LEFT JOIN nutrients n ON n.code = p.code"
        f" WHERE {where}"
    )
    columns = ", ".join(["p.code", "p.product_name", "b.name AS brand", "p.nutriscore_grade", "p.nutriscore_score", *NUTRIENTS])
    # Fiche la plus complète d'abord, puis le nom le plus court, le plus proche de la recherche.
    # Le code, unique, départage le reste : la même recherche rend toujours le même ordre
    order = "p.completeness DESC NULLS LAST, length(p.product_name), p.code"
    with conn.cursor(row_factory=dict_row) as cur:   # dict_row : chaque ligne arrive en dictionnaire, comme make_product l'attend
        total = cur.execute(f"SELECT count(*) AS total {source}", [value]).fetchone()["total"]
        rows = cur.execute(f"SELECT {columns} {source} ORDER BY {order} LIMIT %s", [value, limit]).fetchall()

    products = []
    for row in rows:
        products.append(make_product(row))

    if total == 0:
        status = "not_found"
    elif total == 1:
        status = "ok"
    else:
        status = "ambiguous"
    return {"status": status, "total": total, "products": products}
