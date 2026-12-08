"""Tests de src/products.py : recherche d'un produit sur un petit parquet fabriqué, sans le vrai catalogue."""

import numpy as np
import pandas as pd

from src.products import search_product


def make_parquet(tmp_path):
    """Trois produits dont deux "Comté", le second plus complet, et un yaourt sans fibres renseignées."""
    path = tmp_path / "clean.parquet"
    pd.DataFrame({
        "code": ["111", "222", "333"],
        "product_name": ["Comté AOP 6 mois", "Comté AOP 12 mois", "Yaourt nature"],
        "nutriscore_grade": ["d", "d", "a"],
        "energy_kcal_100g": [400.0, 410.0, 60.0],
        "fat_100g": [33.0, 34.0, 3.0],
        "saturated_fat_100g": [21.0, 22.0, 2.0],
        "sugars_100g": [0.0, 0.0, 4.0],
        "salt_100g": [0.8, 0.9, 0.1],
        "fiber_100g": [0.0, 0.0, np.nan],
        "proteins_100g": [27.0, 28.0, 4.0],
        "completeness": [0.5, 0.9, 0.7],
    }).to_parquet(path)
    return path


def test_search_by_code_gives_one_product(tmp_path):
    result = search_product(make_parquet(tmp_path), code="333")

    assert result["statut"] == "ok"
    assert result["total"] == 1
    assert result["produits"][0]["nom"] == "Yaourt nature"
    assert result["produits"][0]["nutriscore"] == "A"   # mis en majuscule


def test_search_by_name_ignores_case_and_accents(tmp_path):
    # "comte" sans accent ni majuscule trouve les deux "Comté", le plus complet en premier
    result = search_product(make_parquet(tmp_path), nom="comte aop", limite=1)

    assert result["statut"] == "ambigu"
    assert result["total"] == 2          # le total compte tous les produits trouvés
    assert len(result["produits"]) == 1  # la liste respecte la limite
    assert result["produits"][0]["code"] == "222"


def test_search_unknown_product(tmp_path):
    result = search_product(make_parquet(tmp_path), nom="xyzproduitinexistant")
    assert result == {"statut": "introuvable", "total": 0, "produits": []}


def test_search_rejects_bad_arguments(tmp_path):
    # Les arguments viennent du modèle : une erreur lisible plutôt qu'une exception
    clean_path = make_parquet(tmp_path)
    assert "erreur" in search_product(clean_path)
    assert "erreur" in search_product(clean_path, nom="yaourt", limite=9)


def test_search_is_safe_from_sql_injection(tmp_path):
    # Si le code était collé dans la requête, cette valeur rendrait tous les produits
    result = search_product(make_parquet(tmp_path), code="x' OR '1'='1")
    assert result["statut"] == "introuvable"


def test_missing_value_is_none_not_zero(tmp_path):
    fiche = search_product(make_parquet(tmp_path), code="333")["produits"][0]

    assert fiche["nutriments"]["fibres"] is None   # 0 ferait croire que le yaourt n'a pas de fibres
    assert fiche["nutriments"]["sucres"] == 4.0
    assert fiche["donnees_incompletes"] is True
