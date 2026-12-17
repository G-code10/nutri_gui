"""Tests de src/assistant/agent.py : création de l'agent seulement, ses réponses dépendent du modèle et ne se testent pas ici."""

from src.assistant.agent import make_agent
from src.assistant.tools import make_tools


def test_agent_is_created_with_its_four_tools_without_ollama():
    # Créer l'agent ne contacte pas Ollama : ce test passe en CI, où Ollama ne tourne pas
    agent = make_agent(make_tools(None, None, None))

    assert "model" in agent.nodes and "tools" in agent.nodes   # les deux étapes de la boucle de l'agent
    tool_names = sorted(agent.nodes["tools"].bound.tools_by_name)
    assert tool_names == ["rag_search_docs", "rag_search_products", "search_product", "suggest_substitutes"]
