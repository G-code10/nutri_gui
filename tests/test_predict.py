"""Tests de src/ml/predict.py : sauvegarde, rechargement et prédiction d'un seul produit."""

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.ensemble import HistGradientBoostingClassifier

from src.ml.features import FEATURES, NUMERIC_FEATURES, encode_target
from src.ml.modeling import RANDOM_STATE, build_pipeline
from src.ml.predict import load_model, predict_grade

N_PRODUCTS = 100


@pytest.fixture
def saved_model(tmp_path):
    """Petit pipeline entraîné sur 100 produits fabriqués et sauvegardé avec joblib, pour ne pas dépendre du vrai modèle."""
    rng = np.random.default_rng(RANDOM_STATE)
    X = pd.DataFrame({column: rng.uniform(1, 20, N_PRODUCTS) for column in NUMERIC_FEATURES})
    X["aisle"] = rng.choice(["en-sugary-snacks", "en-beverages"], N_PRODUCTS)
    X["aisle2"] = rng.choice(["en-sweets", "en-fruit-juices"], N_PRODUCTS)
    y = pd.Series(rng.choice(list("abcde"), N_PRODUCTS))
    pipeline = build_pipeline(HistGradientBoostingClassifier(max_iter=5, random_state=RANDOM_STATE))
    pipeline.fit(X[FEATURES], encode_target(y))

    path = tmp_path / "model.joblib"
    joblib.dump(pipeline, path)
    return path


PRODUCT = {
    "aisle": "en-sugary-snacks", "aisle2": "en-sweets",
    "energy_kcal_100g": 520, "fat_100g": 30, "saturated_fat_100g": 18, "carbohydrates_100g": 55,
    "sugars_100g": 48, "proteins_100g": 6, "salt_100g": 0.2,
    "fiber_100g": 3, "fruits_vegetables_legumes_100g": 0, "nova_group": 4, "additives_n": 2,
}


def test_predict_grade_returns_a_letter(saved_model):
    model = load_model(saved_model)
    assert predict_grade(model, PRODUCT) in list("abcde")


def test_predict_grade_accepts_missing_features(saved_model):
    """Une étiquette ne donne pas toujours les fibres ou le groupe NOVA : le produit doit quand même être noté."""
    model = load_model(saved_model)
    product = {key: value for key, value in PRODUCT.items() if key not in ("fiber_100g", "nova_group")}
    product["additives_n"] = None
    assert predict_grade(model, product) in list("abcde")


def test_predict_grade_refuses_missing_core_nutrient(saved_model):
    """Le sucre ne manquait jamais dans le train : le prédire sur une médiane donnerait une note trompeuse."""
    model = load_model(saved_model)
    product = {key: value for key, value in PRODUCT.items() if key != "sugars_100g"}
    with pytest.raises(ValueError, match="sugars_100g"):
        predict_grade(model, product)


def test_predict_grade_refuses_core_nutrient_set_to_none(saved_model):
    """Une valeur illisible au scan arrive en None, elle doit être refusée comme une clé absente."""
    model = load_model(saved_model)
    with pytest.raises(ValueError, match="salt_100g"):
        predict_grade(model, {**PRODUCT, "salt_100g": None})
