"""Tests de src/products.py : recherche d'un produit dans la base de test, remplie par la fixture "products_conn" de conftest.py."""

from src.products import search_product


def test_search_by_code_gives_one_product(products_conn):
    result = search_product(products_conn, code="333")

    assert result["status"] == "ok"
    assert result["total"] == 1
    assert result["products"][0]["product_name"] == "Yaourt nature"
    assert result["products"][0]["nutriscore_grade"] == "A"   # mis en majuscule


def test_search_by_name_ignores_case_and_accents(products_conn):
    # "comte" sans accent ni majuscule trouve les deux "Comté", le plus complet en premier
    result = search_product(products_conn, name="comte aop", limit=1)

    assert result["status"] == "ambiguous"
    assert result["total"] == 2          # le total compte tous les produits trouvés
    assert len(result["products"]) == 1  # la liste respecte la limite
    assert result["products"][0]["code"] == "222"


def test_search_by_name_finds_a_word_in_the_middle(products_conn):
    # Les % ajoutés autour du nom : "12 mois" est au milieu de "Comté AOP 12 mois"
    result = search_product(products_conn, name="12 mois")
    assert result["status"] == "ok"
    assert result["products"][0]["code"] == "222"


def test_search_unknown_product(products_conn):
    result = search_product(products_conn, name="xyzproduitinexistant")
    assert result == {"status": "not_found", "total": 0, "products": []}


def test_search_rejects_bad_arguments():
    # Les arguments sont refusés avant toute requête : pas besoin de base, None suffit
    assert "error" in search_product(None)
    assert "error" in search_product(None, name="yaourt", limit=9)


def test_search_is_safe_from_sql_injection(products_conn):
    # Si la valeur était collée dans la requête, elle rendrait tous les produits
    assert search_product(products_conn, code="x' OR '1'='1")["status"] == "not_found"
    assert search_product(products_conn, name="x' OR '1'='1")["status"] == "not_found"


def test_missing_value_is_none_not_zero(products_conn):
    fiche = search_product(products_conn, code="333")["products"][0]

    assert fiche["nutrients"]["fiber_100g"] is None   # 0 ferait croire que le yaourt n'a pas de fibres
    assert fiche["nutrients"]["sugars_100g"] == 4.0
    assert fiche["incomplete_data"] is True
    assert fiche["brand"] is None   # sans marque, le produit est quand même trouvé grâce au LEFT JOIN


def test_complete_product_follows_the_api_contract(products_conn):
    fiche = search_product(products_conn, code="222")["products"][0]

    assert fiche["brand"] == "Fromagerie du Jura"
    assert fiche["nutriscore_score"] == 16
    assert len(fiche["nutrients"]) == 9   # les 9 nutriments du contrat, même vides
    assert fiche["incomplete_data"] is False
