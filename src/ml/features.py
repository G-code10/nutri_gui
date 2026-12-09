"""Features du modèle Nutri-Score : colonnes, chargement de l'export, split et features dérivées.

Les features dérivées se calculent ligne par ligne sans rien apprendre des données. Elles entrent donc dans le
pipeline par un FunctionTransformer et jamais à la main sur le DataFrame.

Données : © Open Food Facts contributors — ODbL.
"""

from __future__ import annotations

import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from src import config
from src.storage.export_features import (
    EXPORT_PREFIX,
    GRADES,
    IDENTIFIER,
    RATIO_MAX,
    RATIOS,
    SPLIT,
    TARGET,
    TEST,
    TRAIN,
)
from src.utils import require_input

CATEGORICAL_FEATURES = ["aisle", "aisle2"]
NUMERIC_FEATURES = [
    *config.CORE_NUTRIENTS,               # les 7 nutriments obligatoires
    "fiber_100g",
    "fruits_vegetables_legumes_100g",
    "nova_group",                         # ordonné de 1 à 4, donc traité comme un nombre
    "additives_n",
]
FEATURES = CATEGORICAL_FEATURES + NUMERIC_FEATURES

ENERGY_GAP = "energy_gap_ratio"
DERIVED_FEATURES = [*RATIOS, ENERGY_GAP]             # les 3 ratios de l'export, plus l'écart d'énergie relatif
ALL_NUMERIC_FEATURES = NUMERIC_FEATURES + DERIVED_FEATURES

# Colonnes jamais features : identifiant, split, cible, et score dont le grade est déduit, ce qui ferait fuiter la réponse
FORBIDDEN = frozenset({IDENTIFIER, SPLIT, TARGET, "nutriscore_score"})

# Plafond de l'écart d'énergie : environ 0,1 % de fiches aberrantes, jusqu'à 1 150,
# fausseraient la standardisation et la logistique
ENERGY_GAP_MAX = 1.0

EXPORT_HINT = "python -m src.storage.export_features"

# Codage de la cible pour les modèles qui exigent des entiers, comme XGBoost : a=0 ... e=4, dans l'ordre du Nutri-Score
GRADE_CODES = {grade: code for code, grade in enumerate(GRADES)}


def load_features(path: Path | None = None, day: datetime.date | None = None) -> pd.DataFrame:
    """Charge l'export donné par "path", sinon celui de la date "day", sinon le plus récent avant.

    Lève FileNotFoundError avec la commande à lancer si aucun export n'existe.
    """
    path = path or require_input(config.EXPORTS_DIR, EXPORT_PREFIX, ".parquet", day, EXPORT_HINT)
    return pd.read_parquet(path)


def split_train_test(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Sépare train et test selon la colonne split figée de l'export.

    Toutes les colonnes sont gardées parce que l'analyse d'erreurs a besoin du code.
    """
    return df[df[SPLIT] == TRAIN], df[df[SPLIT] == TEST]


def features_and_target(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Renvoie X, les 13 features, et y, la cible. Lève KeyError si une feature manque."""
    return df[FEATURES], df[TARGET]


def encode_target(y: pd.Series) -> pd.Series:
    """Convertit les grades a à e en entiers 0 à 4 en gardant l'index et le nom.

    Lève ValueError si une valeur n'est pas un grade.
    """
    unknown = set(y.unique()) - set(GRADES)
    if unknown:
        raise ValueError(f"Valeurs de cible inconnues (attendu {GRADES}) : {sorted(map(str, unknown))}")
    return y.map(GRADE_CODES).astype("int64")


def decode_target(codes: pd.Series | np.ndarray) -> pd.Series | np.ndarray:
    """Convertit les entiers 0 à 4 en grades a à e. Renvoie une Series si l'entrée en est une, sinon un tableau numpy.

    Lève ValueError si un code n'est pas un entier de 0 à 4.
    """
    values = np.asarray(codes)
    if not np.isin(values, np.arange(len(GRADES))).all():
        raise ValueError(f"Codes de cible invalides (attendu 0 à {len(GRADES) - 1})")
    letters = np.asarray(GRADES)[values.astype(int)]
    if isinstance(codes, pd.Series):
        return pd.Series(letters, index=codes.index, name=codes.name)
    return letters


def _safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """Ratio borné à RATIO_MAX, mêmes règles que l'export : 0 si 0/0, manquant si seul le dénominateur vaut 0."""
    ratio = (numerator / denominator.where(denominator != 0)).clip(upper=RATIO_MAX)
    return ratio.mask((denominator == 0) & (numerator == 0), 0.0)


def add_derived_features(X: pd.DataFrame) -> pd.DataFrame:
    """Renvoie une copie de X avec les 4 features dérivées ajoutées. X n'est pas modifié."""
    X = X.copy()
    X["sugars_carbohydrates_ratio"] = _safe_ratio(X["sugars_100g"], X["carbohydrates_100g"])
    X["saturated_fat_ratio"] = _safe_ratio(X["saturated_fat_100g"], X["fat_100g"])
    X["fat_energy_ratio"] = _safe_ratio(9 * X["fat_100g"], X["energy_kcal_100g"])

    # Écart d'énergie relatif, règle 14 : déclarée moins calculée en 4/4/9, divisée par calculée.
    # Manquant si calculée vaut 0, plafonné à ±ENERGY_GAP_MAX
    computed_energy = 4 * X["carbohydrates_100g"] + 4 * X["proteins_100g"] + 9 * X["fat_100g"]
    energy_gap = (X["energy_kcal_100g"] - computed_energy) / computed_energy.where(computed_energy != 0)
    X[ENERGY_GAP] = energy_gap.clip(-ENERGY_GAP_MAX, ENERGY_GAP_MAX)
    return X