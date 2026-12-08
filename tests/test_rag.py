"""Tests de src/rag/ sans Ollama ni base Chroma : fiches produits, lecture du corpus et format des résultats."""

import math

import numpy as np
import pandas as pd
from llama_index.core.schema import NodeWithScore, TextNode

from src.rag.indexing import read_corpus_nodes
from src.rag.product_cards import card_columns, clean_value, make_card, write_cards
from src.rag.search import to_result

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


def test_read_corpus_nodes_keeps_only_chunk_folders(tmp_path):
    folder = tmp_path / "Réduire le sel"
    folder.mkdir()
    (folder / "chunk_1.txt").write_text("Limiter le sel à 5 g par jour.", encoding="utf-8")
    (folder / "chunk_2.txt").write_text("Goûter avant de saler.", encoding="utf-8")
    (tmp_path / "Réduire le sel.md").write_text("document entier, ignoré", encoding="utf-8")

    nodes = read_corpus_nodes(tmp_path)

    assert sorted(node.id_ for node in nodes) == ["doc:Réduire le sel#1", "doc:Réduire le sel#2"]
    assert nodes[0].metadata["source"] == "Réduire le sel"


def test_to_result_gives_back_the_cosine_similarity():
    # Le connecteur rend exp(-distance) : pour une similarité de 0,867, la distance vaut 0,133
    connector_score = math.exp(-0.133)
    node = TextNode(id_="doc:test#1", text="Limitez la charcuterie à 150 g par semaine.", metadata={"source": "test"})

    result = to_result(NodeWithScore(node=node, score=connector_score))

    assert result == {
        "id": "doc:test#1",
        "score": 0.867,
        "texte": "Limitez la charcuterie à 150 g par semaine.",
        "metadonnees": {"source": "test"},
    }
