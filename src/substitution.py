"""Substitution d'un produit par des produits comparables mieux notés, appelée par l'assistant et par l'API.

Placeholder : le moteur viendra avec la segmentation du catalogue. La signature et la forme du résultat
sont déjà celles attendues, pour que l'assistant et l'API n'aient pas à changer ce jour-là.
"""

from __future__ import annotations


def suggest_substitutes(code: str, bio: bool = False, limite: int = 3) -> dict:
    """Ne propose aucun produit, pour que l'assistant n'en invente pas."""
    return {
        "statut": "non disponible",
        "total": 0,
        "produits": [],
        "message": "La substitution n'est pas encore disponible.",
    }
