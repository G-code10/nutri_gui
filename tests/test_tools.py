"""Tests de src/assistant/tools.py : ce que le modèle voit des outils, sans Ollama ni base Chroma."""

import pandas as pd

from src.assistant.tools import make_tools
from src.products import search_product
from src.substitution import suggest_substitutes


def make_parquet(tmp_path):
    path = tmp_path / "clean.parquet"
    pd.DataFrame({
        "code": ["111"],
        "product_name": ["Yaourt nature"],
        "nutriscore_grade": ["a"],
        "energy_kcal_100g": [60.0],
        "fat_100g": [3.0],
        "saturated_fat_100g": [2.0],
        "sugars_100g": [4.0],
        "salt_100g": [0.1],
        "fiber_100g": [0.0],
        "proteins_100g": [4.0],
        "completeness": [0.7],
    }).to_parquet(path)
    return path


def test_tools_names_and_arguments_seen_by_the_model():
    # Les index ne servent qu'à l'appel d'un outil RAG : None suffit pour lire les descriptions
    tools = make_tools(None, None, None)

    seen = {}
    for one_tool in tools:
        seen[one_tool.name] = list(one_tool.args)
    assert seen == {
        "search_product": ["nom", "code", "limite"],   # le parquet n'est pas un argument du modèle
        "suggest_substitutes": ["code", "bio", "limite"],
        "rag_search_docs": ["question"],
        "rag_search_products": ["question", "grade"],
    }


def test_search_product_tool_gives_the_same_result_as_the_function(tmp_path):
    clean_path = make_parquet(tmp_path)
    search_product_tool = make_tools(clean_path, None, None)[0]

    # Le modèle appelle l'outil avec un dictionnaire d'arguments, comme ici
    assert search_product_tool.invoke({"code": "111"}) == search_product(clean_path, code="111")


def test_suggest_substitutes_tool_gives_the_same_result_as_the_function():
    suggest_substitutes_tool = make_tools(None, None, None)[1]
    assert suggest_substitutes_tool.invoke({"code": "111", "bio": True}) == suggest_substitutes("111", bio=True)
