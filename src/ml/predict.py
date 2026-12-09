"""Prédiction du grade Nutri-Score d'un produit avec le modèle retenu, sauvegardé par scripts/log_models_mlflow.py.

Le fichier contient tout le pipeline, préparation comprise : on lui donne les colonnes brutes du produit.
joblib s'appuie sur pickle, qui peut exécuter du code au chargement. Ne charger que nos propres modèles.
"""

from __future__ import annotations

from pathlib import Path

import joblib
import pandas as pd
from sklearn.pipeline import Pipeline

from src import config
from src.ml.features import FEATURES, NUMERIC_FEATURES, decode_target


def load_model(path: Path = config.NUTRISCORE_MODEL_PATH) -> Pipeline:
    """Charge le modèle une seule fois, au démarrage de l'API, et non à chaque prédiction."""
    return joblib.load(path)


def predict_grade(model: Pipeline, product: dict) -> str:
    """Renvoie le grade prédit, de "a" à "e", pour un produit donné sous forme de dictionnaire.

    Lève ValueError s'il manque l'un des 7 nutriments obligatoires : ils ne manquaient jamais dans le train, le modèle
    noterait le produit sur une valeur inventée. Les autres features absentes sont remplacées par la médiane du train.
    """
    missing = []
    for nutrient in config.CORE_NUTRIENTS:
        if product.get(nutrient) is None:
            missing.append(nutrient)
    if missing:
        raise ValueError(f"Nutriments obligatoires manquants : {missing}")

    X = pd.DataFrame([product], columns=FEATURES)
    X[NUMERIC_FEATURES] = X[NUMERIC_FEATURES].astype(float)   # None ou clé absente deviennent NaN
    code = model.predict(X)
    return str(decode_target(code)[0])
