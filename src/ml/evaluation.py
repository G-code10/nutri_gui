"""Évaluation du modèle Nutri-Score : plis, métriques et mesure sur les produits sans jumeau.

Un jumeau est un produit d'entraînement aux 13 features strictement identiques. Le split sépare les produits par
code-barres et non par contenu, donc environ 20 % des produits de validation ont un jumeau que les modèles reconnaissent
par mémoire. La mesure "without_twin" donne la capacité de généralisation réelle.
"""

from __future__ import annotations

import tempfile
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, clone
from sklearn.metrics import accuracy_score, balanced_accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold

from src.ml.features import FEATURES
from src.ml.modeling import RANDOM_STATE

N_SPLITS = 5
N_SINGLE_CALLS = 100   # appels unitaires pour la latence, comme un produit envoyé seul à l'API

# Un seul dictionnaire de métriques partagé par tous les modèles, de la forme nom -> fonction de y_true et y_pred
METRICS = {
    "f1_macro": lambda y_true, y_pred: f1_score(y_true, y_pred, average="macro", zero_division=0),
    "f1_weighted": lambda y_true, y_pred: f1_score(y_true, y_pred, average="weighted", zero_division=0),
    "accuracy": accuracy_score,
    "balanced_accuracy": balanced_accuracy_score,
}


def make_cv() -> StratifiedKFold:
    """Plis de la validation croisée : 5 plis stratifiés mélangés avec une graine fixe, donc les mêmes à chaque appel."""
    return StratifiedKFold(n_splits=N_SPLITS, shuffle=True, random_state=RANDOM_STATE)


def fingerprint(X: pd.DataFrame) -> pd.Series:
    """Empreinte de chaque produit calculée sur ses 13 features. Deux produits identiques ont la même empreinte.

    Les autres colonnes de X, comme le code ou le score, sont ignorées parce qu'un jumeau ne dépend que des features.
    """
    return pd.util.hash_pandas_object(X[FEATURES], index=False)


def _score(y_true: pd.Series, y_pred: np.ndarray) -> dict[str, float]:
    """Les métriques de METRICS, avec NaN pour toutes si le sous-ensemble est vide."""
    if len(y_true) == 0:
        return {name: np.nan for name in METRICS}
    return {name: metric(y_true, y_pred) for name, metric in METRICS.items()}


def evaluate_model(
    pipeline: BaseEstimator,
    X: pd.DataFrame,
    y: pd.Series,
    cv: StratifiedKFold | None = None,
    fingerprints: pd.Series | None = None,
) -> tuple[dict[str, float], pd.Series]:
    """Validation croisée de "pipeline" avec les métriques sur tous les produits et sur ceux sans jumeau, plus les temps.

    Sans "cv" ni "fingerprints", la fonction prend make_cv() et fingerprint de X. Renvoie le résumé, dont les clés
    finissent par _mean ou _std sur les plis, puis les prédictions hors pli alignées sur y.
    """
    cv = cv or make_cv()
    fingerprints = fingerprint(X) if fingerprints is None else fingerprints
    fold_rows = []
    oof_predictions = pd.Series(index=y.index, dtype=object)

    for train_idx, val_idx in cv.split(X, y):
        model = clone(pipeline)   # copie neuve à chaque pli : rien n'est appris d'un pli à l'autre

        start = time.perf_counter()
        model.fit(X.iloc[train_idx], y.iloc[train_idx])
        fit_time = time.perf_counter() - start

        start = time.perf_counter()
        y_pred = model.predict(X.iloc[val_idx])
        predict_time = time.perf_counter() - start

        y_val = y.iloc[val_idx]
        has_twin = fingerprints.iloc[val_idx].isin(set(fingerprints.iloc[train_idx])).to_numpy()

        row = {"fit_time_s": fit_time, "predict_time_s": predict_time}
        row |= _score(y_val, y_pred)
        row |= {f"{name}_without_twin": value for name, value in _score(y_val[~has_twin], y_pred[~has_twin]).items()}
        fold_rows.append(row)
        oof_predictions.iloc[val_idx] = y_pred

    folds = pd.DataFrame(fold_rows)
    summary = {f"{column}_mean": folds[column].mean() for column in folds}
    # Écart-type de population avec ddof=0, comme numpy dans cross_validate
    summary |= {f"{column}_std": folds[column].std(ddof=0) for column in folds}
    return summary, oof_predictions


def evaluate_on_test(
    pipeline: BaseEstimator,
    X_train: pd.DataFrame,
    y_train: pd.Series,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    train_fingerprints: pd.Series | None = None,
) -> tuple[dict[str, float], pd.Series, BaseEstimator]:
    """Ajuste une copie de "pipeline" sur tout le train puis la mesure sur le test, sur tous les produits et sans jumeau.

    Le test ne se regarde qu'une fois par modèle, après toutes les décisions. Renvoie le résumé avec la part de jumeaux
    et les temps, les prédictions alignées sur y_test et le pipeline ajusté. "pipeline" lui-même n'est pas modifié.
    """
    train_fingerprints = fingerprint(X_train) if train_fingerprints is None else train_fingerprints
    model = clone(pipeline)

    start = time.perf_counter()
    model.fit(X_train, y_train)
    fit_time = time.perf_counter() - start

    start = time.perf_counter()
    y_pred = model.predict(X_test)
    predict_time = time.perf_counter() - start

    has_twin = fingerprint(X_test).isin(set(train_fingerprints)).to_numpy()
    summary = {"fit_time_s": fit_time, "predict_time_s": predict_time, "twin_share": float(has_twin.mean())}
    summary |= _score(y_test, y_pred)
    summary |= {f"{name}_without_twin": value for name, value in _score(y_test[~has_twin], y_pred[~has_twin]).items()}
    return summary, pd.Series(y_pred, index=y_test.index, name=y_test.name), model

def model_size_mb(pipeline: BaseEstimator) -> float:
    """Taille en Mo du pipeline complet sérialisé par joblib, donc de ce que l'API devra charger."""
    with tempfile.TemporaryDirectory() as tmp_dir:   # dossier hors du dépôt, supprimé à la sortie du bloc
        path = Path(tmp_dir) / "pipeline.joblib"
        joblib.dump(pipeline, path)
        return path.stat().st_size / 1e6


def single_call_latency_ms(pipeline: BaseEstimator, X: pd.DataFrame) -> float:
    """Médiane en ms de la prédiction d'un seul produit, comme une requête de l'API, sur un pipeline déjà ajusté."""
    one_product = X.iloc[[0]]
    durations = []
    for _ in range(N_SINGLE_CALLS):
        start = time.perf_counter()
        pipeline.predict(one_product)
        durations.append(time.perf_counter() - start)
    return float(np.median(durations)) * 1e3
