"""Enregistre dans MLflow les quatre modèles comparés dans l'ADR-001.

Le script réentraîne les modèles une seule fois et range leurs réglages et leurs métriques dans une base SQLite du
dépôt. L'interface MLflow affiche ensuite les résultats sans rien réentraîner. Les modèles eux-mêmes ne sont pas
enregistrés.

Chaque lancement supprime l'ancienne base mlflow/mlflow.db avant d'enregistrer, donc le script se relance à volonté.
Si le conteneur MLflow tourne, le redémarrer ensuite pour qu'il relise la nouvelle base.

Usage, depuis la racine du dépôt :
    python -m scripts.log_models_mlflow
"""

import mlflow
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from xgboost import XGBClassifier

from src import config
from src.ml.evaluation import (
    evaluate_model,
    evaluate_on_test,
    fingerprint,
    make_cv,
    model_size_mb,
    single_call_latency_ms,
)
from src.ml.features import encode_target, features_and_target, load_features, split_train_test
from src.ml.modeling import RANDOM_STATE, TUNED_PARAMS, build_pipeline
from src.storage.export_features import EXPORT_PREFIX
from src.utils import find_input

MLFLOW_DIR = config.ROOT / "mlflow"
DB_PATH = MLFLOW_DIR / "mlflow.db"
TRACKING_URI = f"sqlite:///{DB_PATH}"
EXPERIMENT = "nutriscore-modeles"
N_JOBS = -1   # tous les coeurs

# Les quatre options de l'ADR-001, avec exactement les réglages du tableau comparatif
MODELS = {
    "hist_gradient_boosting_tuned": HistGradientBoostingClassifier(**TUNED_PARAMS),
    "hist_gradient_boosting": HistGradientBoostingClassifier(random_state=RANDOM_STATE),
    "xgboost": XGBClassifier(random_state=RANDOM_STATE, n_jobs=N_JOBS),
    "random_forest": RandomForestClassifier(random_state=RANDOM_STATE, n_jobs=N_JOBS),
}


def main() -> None:
    export_path = find_input(config.EXPORTS_DIR, EXPORT_PREFIX, ".parquet")
    train, test = split_train_test(load_features(export_path))
    X_train, y_train = features_and_target(train)
    X_test, y_test = features_and_target(test)
    y_train_codes, y_test_codes = encode_target(y_train), encode_target(y_test)   # XGBoost exige des entiers
    train_fingerprints = fingerprint(X_train)
    cv = make_cv()

    MLFLOW_DIR.mkdir(exist_ok=True)
    DB_PATH.unlink(missing_ok=True)   # repart d'une base vide : une exécution par modèle, sans doublon
    mlflow.set_tracking_uri(TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT)

    for name, model in MODELS.items():
        cv_summary, _ = evaluate_model(build_pipeline(model), X_train, y_train_codes, cv, train_fingerprints)
        test_summary, _, fitted = evaluate_on_test(
            build_pipeline(model), X_train, y_train_codes, X_test, y_test_codes, train_fingerprints
        )
        with mlflow.start_run(run_name=name):
            mlflow.log_params(model.get_params())
            mlflow.log_param("export", export_path.name)
            mlflow.log_metrics({f"cv_{key}": value for key, value in cv_summary.items()})
            mlflow.log_metrics({f"test_{key}": value for key, value in test_summary.items()})
            mlflow.log_metric("model_size_mb", model_size_mb(fitted))
            mlflow.log_metric("single_call_latency_ms", single_call_latency_ms(fitted, X_test))
        print(f"{name} : enregistré")


if __name__ == "__main__":
    main()
