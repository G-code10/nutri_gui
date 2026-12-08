"""Tests de src/rag/product_cards.py : écriture des fiches produits, sans le vrai parquet."""

import numpy as np
import pandas as pd

from src.rag.product_cards import card_columns, clean_value, make_card, write_cards

TEMPLATE = "# {product_name}\nSucres : {sugars_100g} g\nNutri-Score : {nutriscore_grade}"


def test_card_columns_reads_the_template():
    assert card_columns(TEMPLATE) == ["product_name", "sugars_100g", "nutriscore_grade"]


def test_clean_value_missing_is_not_zero():
    # Une valeur manquante ne doit jamais devenir 0 : l'assistant croirait que le produit n'en contient pas
    assert clean_value(None) == "non renseigné"
    assert clean_value(np.nan) == "non renseigné"
    assert clean_value(pd.NA) == "non renseigné"


def test_clean_value_formats_text_and_numbers():
    assert clean_value("en:sugary-snacks") == "sugary-snacks"
    assert clean_value(18.200001) == "18.2"
    assert clean_value(345.0) == "345"


def test_make_card_fills_the_template():
    row = {"product_name": "Nutella", "sugars_100g": 56.3, "nutriscore_grade": "e"}
    card = make_card(row, TEMPLATE, card_columns(TEMPLATE))
    assert card == "# Nutella\nSucres : 56.3 g\nNutri-Score : e"


def test_write_cards_replaces_old_cards(tmp_path):
    # Une fiche d'un tirage précédent ne doit pas rester dans le dossier
    (tmp_path / "ancien.md").write_text("ancienne fiche", encoding="utf-8")
    products = pd.DataFrame({
        "code": ["111", "222"],
        "product_name": ["Yaourt", "Pain"],
        "sugars_100g": [4.0, np.nan],
        "nutriscore_grade": ["a", "b"],
    })

    count = write_cards(products, TEMPLATE, card_columns(TEMPLATE), card_dir=tmp_path)

    assert count == 2
    assert sorted(path.name for path in tmp_path.glob("*.md")) == ["111.md", "222.md"]
    assert "non renseigné" in (tmp_path / "222.md").read_text(encoding="utf-8")
