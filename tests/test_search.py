"""Tests de src/rag/search.py : format des résultats, sans Ollama ni base Chroma."""

import math

from llama_index.core.schema import NodeWithScore, TextNode

from src.rag.search import to_result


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
