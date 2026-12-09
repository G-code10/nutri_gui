"""Tests de src/products.py : recherche d'un produit dans la base de test, remplie par la fixture "products_conn" de conftest.py."""

from src.products import search_product


def test_search_by_code_gives_one_product(products_conn):
    result = search_product(products_conn, code="333")

    assert result["statut"] == "ok"
    assert result["total"] == 1
    assert result["produits"][0]["nom"] == "Yaourt nature"
    assert result["produits"][0]["nutriscore"] == "A"   # mis en majuscule


def test_search_by_name_ignores_case_and_accents(products_conn):
    # "comte" sans accent ni majuscule trouve les deux "Comté", le plus complet en premier
    result = search_product(products_conn, nom="comte aop", limite=1)

    assert result["statut"] == "ambigu"
    assert result["total"] == 2          # le total compte tous les produits trouvés
    assert len(result["produits"]) == 1  # la liste respecte la limite
    assert result["produits"][0]["code"] == "222"


def test_search_by_name_finds_a_word_in_the_middle(products_conn):
    # Les % ajoutés autour du nom : "12 mois" est au milieu de "Comté AOP 12 mois"
    result = search_product(products_conn, nom="12 mois")
    assert result["statut"] == "ok"
    assert result["produits"][0]["code"] == "222"


def test_search_unknown_product(products_conn):
    result = search_product(products_conn, nom="xyzproduitinexistant")
    assert result == {"statut": "introuvable", "total": 0, "produits": []}


def test_search_rejects_bad_arguments():
    # Les arguments sont refusés avant toute requête : pas besoin de base, None suffit
    assert "erreur" in search_product(None)
    assert "erreur" in search_product(None, nom="yaourt", limite=9)


def test_search_is_safe_from_sql_injection(products_conn):
    # Si la valeur était collée dans la requête, elle rendrait tous les produits
    assert search_product(products_conn, code="x' OR '1'='1")["statut"] == "introuvable"
    assert search_product(products_conn, nom="x' OR '1'='1")["statut"] == "introuvable"


def test_missing_value_is_none_not_zero(products_conn):
    fiche = search_product(products_conn, code="333")["produits"][0]

    assert fiche["nutriments"]["fibres"] is None   # 0 ferait croire que le yaourt n'a pas de fibres
    assert fiche["nutriments"]["sucres"] == 4.0
    assert fiche["donnees_incompletes"] is True
