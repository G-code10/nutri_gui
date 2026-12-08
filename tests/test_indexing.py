"""Tests de src/rag/indexing.py : lecture du corpus, sans Ollama ni base Chroma."""

from src.rag.indexing import read_corpus_nodes


def test_read_corpus_nodes_keeps_only_chunk_folders(tmp_path):
    folder = tmp_path / "Réduire le sel"
    folder.mkdir()
    (folder / "chunk_1.txt").write_text("Limiter le sel à 5 g par jour.", encoding="utf-8")
    (folder / "chunk_2.txt").write_text("Goûter avant de saler.", encoding="utf-8")
    (tmp_path / "Réduire le sel.md").write_text("document entier, ignoré", encoding="utf-8")

    nodes = read_corpus_nodes(tmp_path)

    assert sorted(node.id_ for node in nodes) == ["doc:Réduire le sel#1", "doc:Réduire le sel#2"]
    assert nodes[0].metadata["source"] == "Réduire le sel"
