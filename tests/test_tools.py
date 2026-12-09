"""Tests de src/assistant/tools.py : ce que le modèle voit des outils, sans Ollama ni base Chroma."""

from src.assistant.tools import make_tools
from src.products import search_product
from src.substitution import suggest_substitutes


def test_tools_names_and_arguments_seen_by_the_model():
    # La connexion et les index ne servent qu'à l'appel d'un outil : None suffit pour lire les descriptions
    tools = make_tools(None, None, None)

    seen = {}
    for one_tool in tools:
        seen[one_tool.name] = list(one_tool.args)
    assert seen == {
        "search_product": ["nom", "code", "limite"],   # la connexion n'est pas un argument du modèle
        "suggest_substitutes": ["code", "bio", "limite"],
        "rag_search_docs": ["question"],
        "rag_search_products": ["question", "grade"],
    }


def test_search_product_tool_gives_the_same_result_as_the_function(products_conn):
    search_product_tool = make_tools(products_conn, None, None)[0]

    # Le modèle appelle l'outil avec un dictionnaire d'arguments, comme ici
    assert search_product_tool.invoke({"code": "111"}) == search_product(products_conn, code="111")


def test_suggest_substitutes_tool_gives_the_same_result_as_the_function():
    suggest_substitutes_tool = make_tools(None, None, None)[1]
    assert suggest_substitutes_tool.invoke({"code": "111", "bio": True}) == suggest_substitutes("111", bio=True)
