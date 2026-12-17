# ADR-001 - Modèle de prédiction du Nutri-Score

Date : 05/12/2026. Statut : acceptée. Les chiffres viennent du notebook de comparaison des modèles.

## Contexte

NutriScope doit prédire le grade Nutri-Score a à e d'un produit à partir de 13 features. Le modèle sera chargé dans l'API de la phase 6, donc sa taille et sa latence sont des contraintes. L'export compte 459 558 produits, dont 367 646 pour le train et 91 912 pour le test. Les quatre modèles ont la même préparation, les mêmes plis et les mêmes métriques.

## Options considérées

Les mesures sont faites sur le test, après ajustement sur tout le train. La taille est celle du pipeline complet sérialisé avec joblib. La latence unitaire est la médiane de 100 prédictions d'un seul produit.

| Option | F1 macro test | F1 macro sans jumeau | Taille | Latence unitaire | Réentraînement |
|---|---|---|---|---|---|
| HistGradientBoosting réglé | 0,9548 | 0,9434 | 27,0 Mo | 35,8 ms | 53,5 s |
| XGBoost par défaut | 0,9326 | 0,9177 | 2,3 Mo | 13,0 ms | 21,4 s |
| HistGradientBoosting par défaut | 0,9233 | 0,9077 | 1,8 Mo | 12,7 ms | 9,2 s |
| Forêt aléatoire | 0,9174 | 0,8933 | 883,3 Mo | 24,5 ms | 6,6 s |

Sur les critères restants, les quatre arbres sont explicables avec SHAP. Seuls les deux HistGradientBoosting dépendent uniquement de scikit-learn, XGBoost ajoute une bibliothèque à maintenir.

## Décision

Nous retenons HistGradientBoosting avec les réglages trouvés par Optuna pour le modèle de production.

## Conséquences

- Gain de 0,022 de F1 macro sur le test face à XGBoost, soit 0,017 sans jumeau. Cet écart dépasse largement l'écart-type des plis, 0,0002 pour le modèle réglé et 0,0004 pour XGBoost.
- La taille de 27 Mo reste raisonnable pour un modèle chargé dans l'API. La forêt aléatoire, avec 883 Mo, est écartée sur ce seul critère.
- La latence unitaire de 35,8 ms est trois fois celle de XGBoost mais reste acceptable pour une API qui répond à un produit à la fois.
- Le réentraînement coûte 54 s, contre 9 s pour le modèle par défaut. C'est supportable pour un réentraînement occasionnel.
- Le pipeline retenu, entraîné sur le train, est sauvegardé avec joblib dans models/nutriscore_hgb.joblib et versionné dans Git. Ses 27 Mo restent sous la limite de 50 Mo. Son run MLflow note ce chemin, ce qui relie le fichier à ses réglages et à ses métriques. L'API le charge avec "load_model" de "src/ml/predict.py", sans dépendre de MLflow.
- Le modèle garde des limites connues : les boissons, les fromages et les matières grasses ont un barème à part que les features ne portent pas, voir la note de limites.

## Révision

Cette décision sera réexaminée dans l'un de ces cas :
- la latence unitaire mesurée dans l'API dépasse 100 ms,
- le F1 macro sans jumeau sur de nouvelles données tombe sous celui de XGBoost par défaut, 0,9177,
- l'écart entre validation croisée et test dépasse 0,02,
- le barème officiel du Nutri-Score change,
- des features dédiées aux boissons, au fromage et aux matières grasses sont ajoutées, ce qui obligera à refaire la comparaison.
