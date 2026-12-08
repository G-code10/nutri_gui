"""Vectorisation du corpus nutrition et des fiches produits, rangés dans Chroma.

Le module écris dans la base chroma
Lancement à la main, quand le corpus ou les fiches changent : python -m src.rag.indexing
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import chromadb
import pandas as pd
from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.schema import TextNode
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.vector_stores.chroma import ChromaVectorStore

from src import config
from src.rag.product_cards import CARD_DIR, clean_value
from src.utils import find_input

CORPUS_DIR = config.DATA_DIR / "corpus"
INDEX_DIR = config.DATA_DIR / "index_rag"
DOCS_COLLECTION = "corpus_nutrition"
CARDS_COLLECTION = "fiches_produits"

# Un seul endroit pour le modèle d'embeddings : l'indexation et la recherche doivent utiliser le même
OLLAMA_URL = os.getenv("OLLAMA_URL") or "http://localhost:11434"
EMBED_MODEL = "qwen3-embedding:0.6b"
QUERY_INSTRUCTION = "Instruct: Retrouver les passages qui répondent à une question sur la nutrition\nQuery:"


def make_embed_model() -> OllamaEmbedding:
    """Modèle d'embeddings partagé par l'indexation et la recherche."""
    return OllamaEmbedding(
        model_name=EMBED_MODEL,
        base_url=OLLAMA_URL,                   # sans "/v1" : LlamaIndex utilise l'API d'Ollama, pas le format OpenAI
        query_instruction=QUERY_INSTRUCTION,   # ajoutée aux questions seulement, pas aux documents
    )


def read_corpus_nodes(corpus_dir: Path = CORPUS_DIR) -> list[TextNode]:
    """Un noeud par morceau déjà découpé du corpus, avec un id stable pour pouvoir citer la source."""
    nodes = []
    for folder in sorted(corpus_dir.iterdir()):
        if not folder.is_dir():   # seuls les dossiers de morceaux comptent, pas les fichiers isolés
            continue
        for chunk_path in folder.glob("chunk_*.txt"):
            number = int(chunk_path.stem.split("_")[1])   # "chunk_12" donne 12
            node = TextNode(
                id_=f"doc:{folder.name}#{number}",
                text=chunk_path.read_text(encoding="utf-8"),
                metadata={"source": folder.name, "chunk": number},
                excluded_embed_metadata_keys=["source", "chunk"],   # seul le texte est vectorisé
            )
            nodes.append(node)
    return nodes


def read_card_nodes(clean_path: Path, card_dir: Path = CARD_DIR) -> list[TextNode]:
    """Un noeud par fiche, avec la note en métadonnée pour pouvoir filtrer par Nutri-Score."""
    # Les fiches font foi : on relit dans le parquet les métadonnées des seuls produits qui ont une fiche
    products = pd.read_parquet(clean_path, columns=["code", "nutriscore_grade", "food_groups_tag_1"])
    products = products.set_index("code")

    nodes = []
    for card_path in sorted(card_dir.glob("*.md")):
        code = card_path.stem   # "3017620422003.md" donne "3017620422003"
        product = products.loc[code]
        node = TextNode(
            id_=f"fiche:{code}",   # id stable : le même produit garde le même id
            text=card_path.read_text(encoding="utf-8"),
            metadata={
                "code": code,
                "nutriscore_grade": product["nutriscore_grade"],   # filtre "uniquement des produits notés A"
                "food_group": clean_value(product["food_groups_tag_1"]),
                "source": "Open Food Facts",
            },
            excluded_embed_metadata_keys=["code", "nutriscore_grade", "food_group", "source"],
        )
        nodes.append(node)
    return nodes


def rebuild_collection(client, name: str, nodes: list[TextNode], embed_model: OllamaEmbedding) -> int:
    """Vide puis remplit une collection, pour qu'aucun morceau obsolète ne reste dans la base."""
    existing = [collection.name for collection in client.list_collections()]
    if name in existing:
        client.delete_collection(name)
    collection = client.create_collection(name, metadata={"hnsw:space": "cosine"})   # distance cosinus

    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)
    VectorStoreIndex(nodes, storage_context=storage_context, embed_model=embed_model)   # vectorise et range
    return collection.count()


def main() -> None:
    embed_model = make_embed_model()
    client = chromadb.PersistentClient(path=str(INDEX_DIR))   # base sur le disque, gardée entre deux lancements

    start = time.perf_counter()
    count = rebuild_collection(client, DOCS_COLLECTION, read_corpus_nodes(), embed_model)
    print(f"{DOCS_COLLECTION} : {count} morceaux en {time.perf_counter() - start:.0f} s")

    start = time.perf_counter()
    clean_path = find_input(config.CLEAN_DIR, config.CLEAN_PREFIX, ".parquet")
    count = rebuild_collection(client, CARDS_COLLECTION, read_card_nodes(clean_path), embed_model)
    print(f"{CARDS_COLLECTION} : {count} fiches en {time.perf_counter() - start:.0f} s")


if __name__ == "__main__":
    main()
