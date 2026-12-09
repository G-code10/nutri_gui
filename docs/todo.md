# À faire

Tâches en cours, reprises des parties "À reprendre" du journal le 26/11/2026 et vérifiées une par une. Le journal garde les décisions et leurs raisons, ce fichier garde ce qui reste à faire. La date entre parenthèses renvoie à l'entrée du journal d'origine.

## Urgent

- [ ] Nettoyage (bloc 2) : aucune règle ne contrôle le format du code-barres. 3 497 produits de la base (environ 0,7 %) ont un code hors norme GS1 (2 de 6 chiffres, 3 495 de 15 à 32 chiffres) : EAN-13 suivis de chiffres en trop, codes internes de magasins ou de grossistes. Tous les codes ne contiennent que des chiffres. (01/12)
    - Décider : écarter ces lignes (code de 8 à 14 chiffres exigé) ou les garder en le justifiant.
    - Si on les écarte : nouvelle règle dans "src/cleaning.py" avec son compte rendu, contrôle dans "src/schema.py" et contrainte "ck_products_code" dans "sql/create_db.sql", tests, puis relancer le pipeline ("all").
    - Conséquences en aval à vérifier : nouvel export (SHA-256 et split différents), modèle à réentraîner, fiches du RAG, motif du code dans l'API ("^\d{1,32}$" dans "tp23-fastapi.ipynb", à remettre à "^\d{8,14}$").

## Notebook TP 21 (assistant)

- [x] 3.9 : fonctions "rag_search_docs" et "rag_search_products" (avec le filtre sur la note), au format id, score, texte, métadonnées. (26/11)
- [x] Sections 4 à 6.1 : outils déclarés avec "@tool", agent avec mémoire courte et "recursion_limit", journal JSONL et traces MLflow. (07/12)
- [ ] Section 6.2 : relire la trace MLflow de l'échange sur la charcuterie et vérifier qu'elle est complète. (07/12)
- [ ] Sections 7 et 8 : scénarios rejouables et bilan. Plan détaillé dans la dernière cellule du notebook. (07/12)
- [x] Corriger l'introduction du notebook : le tableau des outils dit encore "placeholder" pour tous les outils. (26/11, fait le 07/12)
- [x] Section 5 : consigne du prompt système. Si une valeur est "non renseigné", le dire au lieu de l'inventer, et ne jamais donner un chiffre absent de la source. (26/11, fait le 07/12)
- [ ] Section 5 : l'agent doit vérifier que les fiches rendues par "rag_search_products" correspondent à la demande (avec un filtre, des résultats hors sujet restent possibles, score environ 0,5). Consigne ajoutée au prompt le 07/12. Reste à envisager un seuil de score, à fixer sur des exemples. (26/11)
- [ ] Section 7 : rejouer les 3 questions du corpus de la 3.8 avec l'agent (outil choisi, source, fidélité : 50 g de poisson, 10 verres par semaine, pas de chiffre inventé pour les produits sucrés). Ajouter un scénario sur les fibres d'un produit où elles manquent. (26/11)
- [x] Section 4 : docstring de l'outil sur "rag_search_products". Dire quand l'utiliser (une description, pas un code-barres), les valeurs de "grade" (une lettre de A à E), le laisser vide si l'utilisateur dit seulement "sain", et appeler l'outil une fois par note si plusieurs notes sont demandées. (26/11, fait le 07/12)
- [ ] Section 7 : scénario « un yaourt noté A ou B », vérifier dans la trace MLflow que l'agent fait deux appels avec les bonnes lettres. (26/11)
- [ ] Tester les trois hypothèses de la section 5.4 : chaque scénario lancé 3 fois avec un "thread_id" différent, décompte des règles respectées dans "data/assistant_log.jsonl", puis essai sans "explication du Nutri-Score" dans la docstring de "rag_search_docs", puis essai avec un modèle plus gros. (07/12)
- [ ] Revoir le prompt système de "src/assistant/agent.py" et les docstrings des outils de "src/assistant/tools.py". Supprimer les doublons, comme "ambigu" et "citer la source" écrits aux deux endroits. La docstring dit comment marche l'outil, le prompt dit ce que l'agent doit faire. Viser des règles courtes et sans contradiction pour qwen3:8b, puis comparer à l'ancienne version avec les scénarios lancés 3 fois. (08/12)
- [ ] Règle "ambigu" du prompt suivie de façon irrégulière, et code des biscuits envoyé à "suggest_substitutes" sans demander. À revoir après les tests des hypothèses. (07/12)
- [ ] Sources inventées par l'agent (adresse "sante-publice.fr" sans appel à "rag_search_docs") : envisager un contrôle qui signale une adresse absente des résultats d'outils du tour. (07/12)
- [ ] Après le TP 16 : remplacer le placeholder "suggest_substitutes" par la vraie fonction, même signature, et rejouer le scénario "propose mieux". (07/12)
- [ ] Après le TP 16 : écrire "tests/test_substitution.py" pour la vraie fonction de "src/substitution.py", demandé par le TP 16. Vérifier aussi que "test_suggest_substitutes_tool_gives_the_same_result_as_the_function" de "tests/test_tools.py" passe toujours. (08/12)
- [ ] Supprimer "data/mlflow_assistant.db", base de traces abandonnée le 08/12 au profit du serveur MLflow du docker-compose. (08/12)
- [ ] Surveiller la taille de "mlflow/mlflow.db", qui reçoit maintenant les traces de l'assistant. Supprimer les traces de test depuis l'interface MLflow, jamais le fichier. (08/12)
- [ ] Noms des outils en anglais : écart au contrat du TP 18, qui impose "chercher_produit". À signaler à la revue croisée. (23/11)

## RAG dans le code principal (src/rag/)

- [ ] Mise à jour par upsert : supprimer les ids ("delete_nodes") puis ajouter ("insert_nodes"), car le connecteur LlamaIndex ne fait que "add". Tester "delete_nodes" sur des ids absents. (26/11)
- [ ] Fiches pour l'intégralité des produits, avec la durée de vectorisation mesurée. (26/11)
- [ ] Fiches produits : une valeur manquante s'affiche "non renseigné g", l'unité du modèle de fiche reste collée derrière. L'unité ne doit apparaître que si la valeur existe. Le 08/12, l'agent a annoncé 0 g de fibres pour une fiche qui disait "non renseigné g". Revectoriser les fiches après correction. (08/12)
  Piste à explorer, sur une branche à part : retirer les unités écrites en dur dans "docs/template/product_card_light.md", et ajouter dans "src/rag/product_cards.py" un dictionnaire "UNITS", colonne vers unité, utilisé par "make_card" pour ajouter l'unité seulement quand la valeur existe. Puis mettre à jour "test_make_card_fills_the_template" et relancer "product_cards" puis "indexing".
- [ ] Message clair quand MLflow ou Ollama ne répondent pas : le 08/12, l'assistant est resté bloqué sans rien afficher parce que le conteneur MLflow n'était pas démarré. À traiter avec la gestion "assistant indisponible" de l'API. (08/12)
- [ ] Jeu d'évaluation du TP 20 : 30 questions (factuelles, comparatives, 5 pièges hors périmètre) avec réponses et sources attendues, hit rate et MRR, deux améliorations mesurées. La 3.8 n'en compte que 6. (24/11)

## API et base PostgreSQL

- [ ] Mesurer la recherche par nom de "search_product" sur la base entière, après son passage du Parquet à PostgreSQL. Un index B-tree ne servira pas, car "LIKE '%comté%'" cherche au milieu du nom. (09/12)
    - Si c'est trop lent : ajouter une colonne "search_name", le nom sans majuscules ni accents, calculée au chargement. Puis poser un index trigramme "pg_trgm" sur cette colonne. La colonne est nécessaire parce qu'un index ne peut pas être posé sur "unaccent".
    - Mesurer avant et après l'index, et noter aussi le temps de chargement de la base, que l'index rallonge.

## Corpus et licences

- [ ] Écrire "docs/ia/corpus.md" (fichier attendu par le TP 19) : les 25 sources du corpus du collègue avec titre lisible, éditeur, URL, date et licence, et les sources écartées (PNNS 5, dossier "Non Conservés"). (24/11 et 25/11)
- [ ] Lire les conditions d'utilisation de Manger Bouger et de Santé publique France, les éditeurs du corpus actuel. (24/11)
- [ ] Demander au collègue la provenance des fichiers et sa stratégie de découpage, pour pouvoir la justifier (demandé au TP 19). (25/11)

## Sécurité et configuration

- [ ] Ajouter ".env" au ".gitignore" par précaution : "load_dotenv" le lit, et une clé d'API écrite dedans partirait sur Git. Le fichier n'existe pas encore. (26/11)
- [x] Si MLflow passe à un stockage SQLite, ajouter "mlflow.db" au ".gitignore". (23/11) Décision inverse : "mlflow/mlflow.db" est commitée pour garder l'origine du modèle retenu, voir l'ADR-001. (08/12)
- [ ] "load_image" (atelier scanner) : les EXIF sont bien retirés quand l'image est ré-encodée, mais une photo JPEG ou PNG sans "max_size" est renvoyée telle quelle, avec ses EXIF (dont la position GPS). À corriger avant tout envoi chez un fournisseur en ligne. (23/11, vérifié le 26/11)
- [ ] Au déploiement (J6) : serveur MLflow dans docker-compose avec ses données dans PostgreSQL, et Chroma en mode serveur si l'API et l'indexation y accèdent en même temps. (23/11 et 25/11)

## ML (bloc 3)

- [x] Sauvegarde du modèle retenu et fonction de prédiction pour un seul produit. (23/11, fait le 07/12)
    - Choix : joblib dans "models/nutriscore_hgb.joblib", chemin noté dans le run MLflow. Code dans "scripts/log_models_mlflow.py" et "src/ml/predict.py", tests dans "tests/test_predict.py".
- [ ] Lancer "python -m scripts.log_models_mlflow" pour produire "models/nutriscore_hgb.joblib", vérifier sa taille, puis le commiter. Le script recrée "mlflow/mlflow.db". (07/12)
- [ ] Mesurer la baisse du F1 macro quand les colonnes absentes d'une étiquette (nova_group, aisle, aisle2, peut-être fruits-légumes et additifs) sont mises à NaN, sur une validation tirée du train et pas sur le test. (23/11)

## Nettoyage (bloc 2)

- [x] Drapeaux "_missing" redondants : décider s'il faut les retirer. (26/11, fait le 03/12)
    - Constat : dans le parquet nettoyé, les drapeaux "<col>_missing" des colonnes restées vides (fibres, sucres, glucides, protéines, matières grasses, fruits et légumes, nova, nom, marque, ingrédients) valent exactement "<col> IS NULL". Vérifié pour les fibres : 249 269 drapeaux pour 249 269 valeurs vides.
    - Ils ne servent nulle part en aval : la base ne les stocke pas ("sql/create_db.sql", ligne 12), l'export d'entraînement ne les contient pas, et le pipeline du modèle recrée son propre indicateur avec "SimpleImputer(add_indicator=True)" ("src/ml/modeling.py", ligne 35). Les fiches produits ne les lisent pas non plus.
    - La justification écrite dans "sql/create_db.sql" ("ils vivent dans le Parquet pour le ML") n'est donc plus vraie.
    - Règle retenue : un drapeau qui vaut exactement "<col> IS NULL", qui n'est utilisé ni en base ni dans les features, et qu'on ne sait pas justifier, ne sert à rien. Seuls les drapeaux qui gardent une information perdue autrement ont leur place : "grade_not_applicable", "saturated_fat_100g_missing" et "energy_kcal_100g_missing" (valeur remplie ou recalculée).
    - Pour les retirer : vérifier "allergens_missing" à part (NULL et chaîne vide n'ont pas le même sens), retirer la colonne de "FLAG_COLUMNS" ("src/cleaning.py"), adapter les tests ("tests/test_cleaning.py", "test_missing_strategy_nominal", "tests/test_convert_parquet.py" lignes 36 et 114) et le commentaire de "sql/create_db.sql".
- [ ] Information bio absente de toute la chaîne : "labels_tags" n'est pas extraite, donc le paramètre "bio" de "suggest_substitutes" ne peut rien filtrer. Le TP 16 en a besoin pour proposer des substituts bio. (09/12)
    - Extraire "labels_tags" dans "src/extract.py".
    - En déduire un booléen "is_organic" au nettoyage dans "src/cleaning.py", vrai si une étiquette bio y figure, par exemple "en:organic" ou "fr:ab-agriculture-biologique". Garder seulement le booléen, pas la liste.
    - Le contrôler dans "src/schema.py", l'ajouter à "products" dans "sql/create_db.sql" et au chargement dans "src/storage/load_db.py".
    - Il doit être dans le Parquet nettoyé, lu par le TP 16 pour la segmentation, et dans la base, lue par l'API et l'assistant.
    - Tests de chaque étape, puis relancer le pipeline ("all").
    - Tant que ce n'est pas fait, l'agent passe "bio" à True sans que l'utilisateur l'ait demandé, vu au test du 09/12. Envisager de retirer "bio" de l'outil en attendant.
- [ ] Estimer les fruits-légumes à partir de la catégorie. (TP 14)
- [ ] Marquer comme suspect le grade d'une fiche dont l'énergie a été corrigée. (TP 14)
- [ ] Après l'EDA (TP 10, pas encore faite) : revoir les requêtes du benchmark et "docs/data/benchmark.md". (TP 12)
- [ ] Script de téléchargement de "food.parquet" dans "scripts/". Un brouillon existe : "notebooks/guillaume/download_parquet.py". (TP 13)

## Documentation

- [ ] Mettre à jour "docs/architecture.md" : il cite encore les anciennes commandes ("python -m src.extract", "src.clean_pipeline") au lieu de "python -m nutriscope.pipeline", un nettoyé non daté, et l'entraînement "À faire, TP 14". (TP 12 et TP 13)
- [ ] Rédiger une ADR sur les choix d'outils de l'assistant (LangChain, LlamaIndex, Chroma, MLflow). (23/11)
- [ ] Reporter la justification des nouvelles librairies dans le README, qui n'en cite aucune. (23/11)

## Simplification du code

- [ ] Retirer "from __future__ import annotations" des modules où elle ne sert à rien : "src/ml/evaluation.py", "features.py", "modeling.py", "predict.py", "src/rag/indexing.py", "product_cards.py", "search.py". Le projet exige Python 3.12, où "str | None" fonctionne sans elle. La garder dans "src/utils.py", où l'annotation "pd.Series" en dépend. Sur une branche à part, puis lancer les tests. (08/12)
