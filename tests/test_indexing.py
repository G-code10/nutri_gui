"""Tests de src/rag/indexing.py : lecture du corpus et mise à jour des fiches, sans Ollama ni base sur le disque."""

import chromadb
import pandas as pd
from llama_index.core import MockEmbedding

from src.rag.indexing import CARDS_COLLECTION, read_card_nodes, read_corpus_nodes, rebuild_collection, update_cards_collection


def test_read_corpus_nodes_keeps_only_chunk_folders(tmp_path):
    folder = tmp_path / "Réduire le sel"
    folder.mkdir()
    (folder / "chunk_1.txt").write_text("Limiter le sel à 5 g par jour.", encoding="utf-8")
    (folder / "chunk_2.txt").write_text("Goûter avant de saler.", encoding="utf-8")
    (tmp_path / "Réduire le sel.md").write_text("document entier, ignoré", encoding="utf-8")

    nodes = read_corpus_nodes(tmp_path)

    assert sorted(node.id_ for node in nodes) == ["doc:Réduire le sel#1", "doc:Réduire le sel#2"]
    assert nodes[0].metadata["source"] == "Réduire le sel"


def test_update_cards_collection_only_revectorizes_changes(tmp_path):
    # Petit parquet et petites fiches fabriqués, base Chroma en mémoire, faux modèle d'embeddings : pas besoin d'Ollama
    clean_path = tmp_path / "clean.parquet"
    pd.DataFrame({
        "code": ["111", "222", "333", "444"],
        "nutriscore_grade": ["a", "b", "a", "c"],
        "food_groups_tag_1": ["en:milk", "en:cereals", "en:fruits", "en:legumes"],
    }).to_parquet(clean_path)
    card_dir = tmp_path / "cards"
    card_dir.mkdir()
    for code in ["111", "222", "333"]:
        (card_dir / f"{code}.md").write_text(f"Fiche {code}", encoding="utf-8")

    client = chromadb.EphemeralClient()
    embed_model = MockEmbedding(embed_dim=8)
    rebuild_collection(client, CARDS_COLLECTION, read_card_nodes(clean_path, card_dir), embed_model)

    # 111 inchangé, 222 modifié, 333 disparu, 444 nouveau
    (card_dir / "222.md").write_text("Fiche 222 modifiée", encoding="utf-8")
    (card_dir / "333.md").unlink()
    (card_dir / "444.md").write_text("Fiche 444", encoding="utf-8")

    changes = update_cards_collection(client, clean_path, embed_model, card_dir)

    assert changes == {"added": ["444"], "modified": ["222"], "removed": ["333"]}
    stored = client.get_collection(CARDS_COLLECTION).get(include=["documents"])
    stored_texts = dict(zip(stored["ids"], stored["documents"]))
    assert stored_texts == {"fiche:111": "Fiche 111", "fiche:222": "Fiche 222 modifiée", "fiche:444": "Fiche 444"}

    # Relancée sans changement, la mise à jour ne fait rien
    assert update_cards_collection(client, clean_path, embed_model, card_dir) == {"added": [], "modified": [], "removed": []}
