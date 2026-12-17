"""Recherche dans la base Chroma remplie par "indexing.py".

Ce module ne fait que lire la base
Les index s'ouvrent une seule fois, au démarrage de l'assistant ou de l'API, puis servent à chaque question.
"""

from __future__ import annotations

import chromadb
import numpy as np
from llama_index.core import VectorStoreIndex
from llama_index.core.vector_stores import MetadataFilter, MetadataFilters
from llama_index.vector_stores.chroma import ChromaVectorStore

from src.rag.indexing import CARDS_COLLECTION, DOCS_COLLECTION, INDEX_DIR, make_embed_model


def open_index(name: str) -> VectorStoreIndex:
    """Rouvre une collection existante sans rien revectoriser, avec le même modèle d'embeddings que l'indexation."""
    client = chromadb.PersistentClient(path=str(INDEX_DIR))
    collection = client.get_collection(name)   # erreur si la collection n'existe pas : lancer d'abord indexing.py
    vector_store = ChromaVectorStore(chroma_collection=collection)
    return VectorStoreIndex.from_vector_store(vector_store, embed_model=make_embed_model())


def open_docs_index() -> VectorStoreIndex:
    return open_index(DOCS_COLLECTION)


def open_cards_index() -> VectorStoreIndex:
    return open_index(CARDS_COLLECTION)


def to_result(result) -> dict:
    """Rend chaque résultat au même format, id, score, texte et métadonnées, simple à lire et à citer pour l'agent."""
    distance = -np.log(result.score)   # le connecteur Chroma rend exp(-distance) et non la similarité
    return {
        "id": result.node.id_,
        "score": round(1 - distance, 3),   # similarité cosinus : 1 = même sens
        "texte": result.node.text,
        "metadonnees": result.node.metadata,
    }


def rag_search_docs(index: VectorStoreIndex, question: str, k: int = 3) -> list[dict]:
    """Cherche les k morceaux du corpus nutrition les plus proches de la question."""
    results = []
    for result in index.as_retriever(similarity_top_k=k).retrieve(question):
        results.append(to_result(result))
    return results


def rag_search_products(index: VectorStoreIndex, question: str, grade: str | None = None, k: int = 3) -> list[dict]:
    """Cherche les k fiches les plus proches, en ne gardant que la note "grade" si elle est donnée."""
    filters = None
    if grade:
        # filtre exact sur la métadonnée, les notes sont stockées en minuscules ("a" à "e")
        filters = MetadataFilters(filters=[MetadataFilter(key="nutriscore_grade", value=grade.lower())])
    results = []
    for result in index.as_retriever(similarity_top_k=k, filters=filters).retrieve(question):
        results.append(to_result(result))
    return results
