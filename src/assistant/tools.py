"""Outils de l'assistant : ce que le modèle peut appeler, et la description qu'il en lit pour choisir.

Les docstrings des outils sont écrites pour le modèle, pas pour un développeur : il ne voit qu'elles.
"""

import psycopg
from langchain_core.tools import tool
from llama_index.core import VectorStoreIndex

from src.products import search_product
from src.rag.search import rag_search_docs, rag_search_products
from src.substitution import suggest_substitutes


def make_tools(conn: psycopg.Connection, docs_index: VectorStoreIndex, cards_index: VectorStoreIndex) -> list:
    """Les outils reçoivent ici la connexion à la base et les index, que le modèle ne voit pas et ne peut pas changer."""

    @tool("search_product")
    def search_product_tool(nom: str = "", code: str = "", limite: int = 3) -> dict:
        """Cherche un produit précis dans la base NutriScope, par son code-barres ou par son nom.
        À utiliser quand l'utilisateur nomme un produit ou donne un code-barres.
        Donner le code-barres s'il est connu, sinon le nom ou une partie du nom.
        Statut "ambigu" : plusieurs produits correspondent, les montrer avec le total et demander lequel.
        Statut "introuvable" : le dire, ne rien inventer."""
        return search_product(conn, nom=nom, code=code, limite=limite)

    @tool("suggest_substitutes")
    def suggest_substitutes_tool(code: str, bio: bool = False, limite: int = 3) -> dict:
        """Propose des produits comparables mieux notés qu'un produit donné.
        À utiliser quand l'utilisateur demande mieux, plus sain ou une alternative.
        Il faut le code-barres du produit de départ, l'obtenir d'abord avec search_product.
        Mettre bio à True si l'utilisateur demande du bio."""
        return suggest_substitutes(code=code, bio=bio, limite=limite)

    @tool("rag_search_docs")
    def rag_search_docs_tool(question: str) -> list:
        """Cherche des passages dans les documents officiels de nutrition, Manger Bouger et Santé publique France.
        À utiliser pour une question générale : quantités conseillées, fréquence, explication du Nutri-Score.
        Toujours citer la source rendue dans les métadonnées."""
        return rag_search_docs(docs_index, question)

    @tool("rag_search_products")
    def rag_search_products_tool(question: str, grade: str = "") -> list:
        """Cherche des fiches produits proches d'une description, par exemple "un yaourt nature".
        À utiliser pour une description, pas pour un nom exact ni un code-barres.
        grade : une seule lettre de A à E pour ne garder que cette note. Laisser vide si l'utilisateur dit seulement "sain".
        Pour plusieurs notes, par exemple A ou B, appeler l'outil une fois par note.
        Vérifier que les fiches rendues correspondent bien à la demande."""
        return rag_search_products(cards_index, question, grade=grade or None)   # "" devient None : pas de filtre

    return [search_product_tool, suggest_substitutes_tool, rag_search_docs_tool, rag_search_products_tool]
