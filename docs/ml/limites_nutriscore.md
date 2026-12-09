# Limites du modèle Nutri-Score

Modèle : HistGradientBoosting réglé, voir docs/decisions/ADR-001-modele-nutriscore.md. Tous les chiffres viennent du test de 91 912 produits, mesuré une seule fois, avec le notebook de comparaison des modèles.

## 1. Ce que le modèle sait faire

- Le F1 macro est de 0,9548 et l'accuracy de 0,9620. Sans les produits qui ont un jumeau dans le train, le F1 macro reste à 0,9434.
- Le modèle se trompe sur 3 491 produits, soit 3,8 %.
- Parmi ces erreurs, 81,6 % sont à un seul cran, par exemple b prédit c. Seulement 60 erreurs, soit 1,7 %, sont à trois crans ou plus.
- Pour l'utilisateur, le grade annoncé est donc le bon ou le voisin dans plus de 99 % des cas.

## 2. Les classes difficiles

- Le grade b est le plus difficile. Son rappel est de 0,91, et de 0,88 sans jumeau. Il est confondu avec c dans 5 % des cas et avec a dans 4 %.
- Les autres grades ont un rappel de 0,94 à 0,98.
- Les couples d'erreurs les plus fréquents sont b prédit c, c prédit d, c prédit b, b prédit a et e prédit d. La confusion entre b et c représente près d'un quart des erreurs.
- La cause est le barème lui-même. Un produit à un point d'un seuil change de grade, et le modèle hésite pour les mêmes raisons que le barème.

## 3. Les rayons non couverts ou fragiles

- Boissons alcoolisées : 7 produits seulement dans le test, scores non interprétables. Ce rayon est hors du périmètre du Nutri-Score.
- Boissons : 5 848 produits, F1 macro de 0,78 et de 0,75 sans jumeau, alors que l'accuracy est de 0,93. Le barème des boissons a un algorithme à part, avec des échelles plus sévères et des édulcorants, que nos features ne portent pas. Le modèle ne peut que l'approcher par le rayon.
- Produits sans rayon, "unknown" : 7 247 produits, F1 macro de 0,92 et plus forte part d'erreurs graves, 2,6 % à deux crans ou plus. Sans catégorie, le modèle ne sait pas quelle règle du barème s'applique.
- Fruits et légumes : 5 888 produits, F1 macro de 0,91. La teneur en fruits est souvent non renseignée ou estimée à partir des ingrédients.
- Les autres rayons ont un F1 macro de 0,94 à 0,98.
- Le seuil de fiabilité est de 100 produits dans le test. En dessous, les scores d'un rayon sont signalés comme peu fiables.

## 4. Quand ne pas faire confiance au modèle

Dans ces situations, l'application doit s'abstenir ou afficher un avertissement plutôt qu'annoncer une lettre seule.

- Ne pas afficher de prédiction pour le rayon boissons alcoolisées. Le barème n'y est pas défini par nos features et le rayon n'a que 7 produits dans le test.
- Quand la marge entre les deux grades les plus probables est inférieure à 0,10, afficher les deux grades, b ou c et d ou e, au lieu d'un seul. Cela concerne 411 produits du test, dont environ la moitié sont des erreurs.
- Pour une boisson, afficher la prédiction comme indicative. Exemple : une boisson à l'aloe, réelle d et prédite e, avec des probabilités de 0,496 et 0,502.
- Pour un produit sans rayon, ne pas annoncer une lettre seule sans avertissement, car c'est là que les erreurs graves sont les plus fréquentes.
- Pour un fromage ou un plat à base de fromage rangé hors du rayon fromages, signaler l'incertitude. La règle du fromage, qui compte toujours les protéines, n'est pas portée par nos features. Exemple : une fondue réelle d et prédite e.
- Pour une matière grasse, signaler l'incertitude quand la marge est faible. Cet algorithme utilise des composantes que nos features ne portent pas toutes. Exemple : un duo huile et beurre bien prédit, mais avec des probabilités de 0,499 et 0,501.
- Quand la teneur en fruits et légumes n'est pas déclarée et que le score est proche d'un seuil, signaler l'incertitude. Exemple : une mangue séchée à 60 % de fruits, réelle e et prédite d.
- Ne pas se fier à la probabilité pour repérer une fiche aux nutriments faux. Les fiches fausses produisent des erreurs franches et très confiantes, que la marge ne détecte pas.

## Pistes pour réduire ces limites

- Ajouter une feature "boisson" dérivée de la catégorie, et le nombre d'édulcorants.
- Ajouter une feature "fromage" dérivée des catégories Open Food Facts.
- Ajouter l'énergie provenant des saturés pour les matières grasses.
- Exclure les boissons alcoolisées de l'export.
- Chaque ajout obligerait à refaire la comparaison et à réviser l'ADR.
