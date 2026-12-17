# Journal de bord

# TP1 - Démarrage

### Choix du format

Format Parquet retenu : plus léger que le CSV (7,2 Go contre 9 Go) et il permet de lire les colonnes séparément.

# TP2 - Profiling & périmètre

Taux de valeurs vides renseigné sur la majorité des colonnes du périmètre.
À vérifier : les colonnes proches de 0 % de vides ont sûrement une structure imbriquée, il faudra l'éclater pour retrouver les vrais vides.

# TP3 - Le dépôt au propre

Dépôt nutriscope créé : branche main protégée, branche features, .gitignore, pull request obligatoire.

# TP4 - La base nutriscope

sql/create_db.sql créé, avec les noms de colonnes traduits en anglais (écart à l'énoncé).

# TP5 - Parties prenantes et persona

Carte des parties prenantes, 3 personas, trame d'entretien et un entretien réel : docs/cadrage/parties_prenantes.md.

# TP6 - Opportunités et concurrence

Benchmark de l'existant, matrice comparative, SWOT et proposition de valeur : docs/cadrage/benchmark.md.

# TP7 - KPI, coûts & ROI

KPI, hypothèses de coûts et revenus, ROI sur les trois scénarios : docs/cadrage/kpi_roi.xlsx.
Limite : certaines valeurs (nombre de tokens) sont inventées, le ROI est à revoir.

# TP8 - Note de cadrage & backlog

Note de cadrage et backlog outillé : docs/cadrage/planning.md.

# TP9 - Nettoyage industrialisé

À partir de ce TP, chacun travaille sur son propre dépôt : nos niveaux sont très différents, et sur un dépôt commun un seul développeur aurait écrit l'essentiel du code. Seul, je m'approprie mieux les méthodes des TP.

### Fait

- src/cleaning.py : 15 règles enchaînées par clean() dans l'ordre du TP.
- 171 tests : pour chaque règle, un cas normal, un cas limite, la pureté et l'idempotence.
- docs/data/strategie_manquants.md : stratégie de manquants par colonne, appliquée par le code.
- Rapport de nettoyage généré (docs/data/rapport_nettoyage.md), identique d'une exécution à l'autre.
- Base PostgreSQL : 6 tables avec clés et contraintes CHECK, création et chargement en deux scripts.
- Pipeline testé sur la table complète : 4 636 471 lignes lues, 1 586 106 gardées, en 4 min 22 (pic mémoire 10,2 Go à la lecture).

### Décidé

- La base ne reçoit que des données nettoyées, parce qu'elle porte des CHECK.
- Mot de passe dans db.env (hors Git) ; les tests utilisent une base séparée, avec un garde-fou contre la vraie base.
- Unités avant bornes, comme le TP : un sel aberrant avec un sodium valide fait perdre les deux, on ne sait pas lequel est faux.
- Pas d'imputation dans le nettoyage : elle se fait dans le pipeline ML, après le split, pour éviter la fuite de données.

### Corrigé en route

- Règle 13 non idempotente : une ligne était comptée modifiée à chaque passage sans changer. Corrigé en ne comptant que les vraies modifications.
- Chargement PostgreSQL refusé à cause de caractères nuls dans brands : ajout d'une sous-règle qui les retire.

### Points ouverts

- Énergie : 612 lignes au rapport kJ/kcal hors plage et 69 à 0 kcal avec des macronutriments, surtout des petites valeurs mal arrondies. Laissé tel quel.
- Rayon unknown pour 18,9 % des produits (catégories présentes mais pas de food_groups_tag_1). Conforme à l'énoncé, à garder en tête pour les analyses par rayon.
- 2 849 Nutri-Scores hors −15..40 (0,2 %), laissés tels quels.

### Écarts avec l'énoncé

- Parquet Open Food Facts au lieu de echantillon_france.csv : les comptes de l'énoncé ne sont pas comparables.
- Rayon = food_groups_tag_1 au lieu de pnns_groups_1.
- PostgreSQL au lieu de SQLite, pandas 3.0 au lieu de 2.3.

# TP10 - Analyse exploratoire

Passé pour le moment.

# TP11 - Datastorytelling

Passé pour le moment.

# TP12 - Parquet & DuckDB

### Décisions

- CSV non mesuré dans le benchmark, parce que le Parquet est retenu depuis le TP 1. Le bonus « DuckDB sur CSV » est remplacé par DuckDB sur le Parquet non partitionné, pour mesurer l'effet du partitionnement.
- Mémoire mesurée avec psutil, parce que le module resource n'existe pas sous Windows.
- Deux documents : benchmark_mesures.md, généré par le script, et benchmark.md, rédigé à la main.
- Journal des durées écrit par le pipeline, pour n'avoir aucune mesure saisie à la main.
- Export features :
    tolérance de 0,5 dans les filtres (sucres ≤ glucides + 0,5), comme au nettoyage, au lieu de l'inégalité stricte de l'énoncé.
    ratios bornés à [0, 1], parce que des dénominateurs minuscules donnaient des ratios jusqu'à 1 million.
    schéma daté (features_nutriscore_<AAAAMMJJ>.schema.json) pour que plusieurs exports coexistent.
    pas de colonnes _missing : les manquants sont traités dans le pipeline ML.
- Les schémas JSON restent à côté de leurs données dans data/, hors Git.

# TP13 - Pipeline bout-en-bout

### Décisions

- Point d'entrée unique : python -m nutriscope.pipeline [load|clean|load_db|parquet|export|all|reset]. Pas de Makefile, parce que make n'est pas installé par défaut sous Windows.
- Ancien src/pipeline.py renommé src/clean_pipeline.py pour ne pas avoir deux pipeline.py.
- Les cinq étapes ont la même signature et reçoivent le même contexte, créé une fois au lancement.
- Contrôles automatiques : la base est vérifiée après chargement, le Parquet est comparé à la base.
- Sorties datées (<nom>_<AAAAMMJJ>) : chaque étape lit la sortie la plus récente de l'étape d'avant, sinon elle dit quelle étape lancer.
- Trois versions gardées par sortie ; les exports ne sont jamais supprimés, parce qu'ils sont figés.
- Manifeste avec le SHA-256 de la source et du brut, pour prouver d'où viennent les données.
- Trois périmètres : France (par défaut), --full, --sample.
- Split : colonne split dans l'export, stratifiée sur le grade, 20 % de test, graine 42, figée pour que tous les modèles soient comparés sur le même test (méthode revue le 16/11).
- pyproject.toml ajouté pour pip install -e . (non demandé, cité dans le dépannage de l'énoncé).
- docker-compose.yml versionné ; le mot de passe reste dans db.env.

### Écarts à l'énoncé

- Noms d'étapes en anglais (load, clean, load_db, parquet, export).
- Export nommé features_nutriscore_<AAAAMMJJ> au lieu de features_<AAAAMMJJ>.
- Pas de data/db/ : la base est un serveur PostgreSQL dans Docker.

### Résultats

- Extrait France : 1 247 336 lignes brutes, 521 240 nettoyées, 456 380 dans l'export. Pipeline complet en 2 min environ : pas besoin d'orchestrateur.
- Reproductibilité : export du 10/11 refait dans un clone neuf, même SHA-256 que celui du 09/11 (avant le changement de split du 16/11).
- README testé dans un clone neuf, manques corrigés.

# TP 14 - Prédire le Nutri-Score (classification a→e)

### Synthèse

La forêt aléatoire (class_weight="balanced") obtient un F1 macro de 0,920 sur le test (0,898 sans les jumeaux), contre 0,77 pour la régression logistique et 0,09 pour la classe majoritaire. Ses erreurs portent sur des grades voisins, et les plus confiantes viennent des données (fiches fausses, catégorie absente, boissons), pas du modèle.

### Données

Export features avec split figé, validation croisée à 5 plis dans le train, test regardé une seule fois.
Features : nutriments, fibres, fruits-légumes, NOVA, additifs, rayons, 3 ratios et l'écart d'énergie ; imputation médiane, standardisation, one-hot.

### Constats

- L'accuracy trompe : la classe majoritaire a 0,29 d'accuracy mais 0,09 de F1 macro, d'où le choix du F1 macro.
- Jumeaux : 20 % des produits de validation ont un jumeau exact dans le train, ce qui gonfle le F1 d'environ 0,02. Mesure « sans jumeau » ajoutée.
- Fuite : nutriscore_score donnait 0,994 de F1 ; retiré des features, avec un garde-fou testé.
- Importances cohérentes avec le barème Nutri-Score (sel, sucres, saturés en tête).
- Déséquilibre des classes : class_weight="balanced" retenu, SMOTE n'apporte rien de plus.

### Actions pour le TP 9

Déplacé dans docs/todo.md le 26/11.
Limite : les produits notés avec l'algorithme des boissons.

# 16/11/2026 - Refactorisation de export_features.py

Objectif : modifier le fichier pour pouvoir l'expliquer plus simplement (détail dans le commit 2548d17).

### Décisions

- Split : train_test_split de scikit-learn (stratifié sur le grade, graine 42, 20 % de test) à la place du générateur fait main, parce que c'est l'outil standard, plus court et plus facile à justifier.
- Requête SQL écrite en clair dans _build_query, parce qu'elle se lit d'un coup au lieu d'être assemblée par plusieurs fonctions.
- Schéma allégé (plus de ratios plafonnés, de politique de manquants ni d'infos Git), parce que ces informations n'étaient pas demandées et compliquaient le code.

### Conséquences à connaître

- Le split a changé : un nouvel export n'aura plus le même SHA-256 que ceux du 09/11 et du 10/11.
- La politique de manquants n'est plus dans le schéma : la lire dans cleaning.DEFAULT_MISSING_STRATEGY.

# 23/11/2026 - Préparation de l'assistant (TP 21)

Objectif : décider comment construire l'assistant conversationnel (agent, RAG, outils ML et DL) à partir du cours 006 sur les frameworks LLM.

### Décisions

- L'agent n'est pas une compétence du référentiel en lui-même. Il sert surtout C1.5 (présenter les modèles aux utilisateurs) et C3.1 (veille, IA générative). Il devra être exposé par une API web, un notebook ne suffit pas.
- Deux outils distincts pour un produit. La recherche par code-barres dans la base renvoie le grade déjà connu, sans ML. La prédiction du Nutri-Score ne sert que pour un produit inconnu, à partir de son étiquette scannée, parce que prédire un grade déjà en base n'a pas d'intérêt.
- LlamaIndex pour le RAG, LangChain pour orchestrer l'assistant. Le corpus sera fait de documents bruts de formats variés : LlamaIndex fournit leur lecture, leur découpage et leur réindexation, qu'il faudrait sinon écrire à la main format par format. Je veux aussi maîtriser cet outil pour des utilisations futures. Ses vecteurs sont stockés dans Chroma. LlamaIndex ne fait que chercher, c'est LangChain qui génère les réponses (pas de llama-index-llms-ollama). LangSmith est écarté parce que c'est un service en ligne (les conversations sortiraient de la machine).
- MLflow pour le suivi, en local. Côté ML, chaque entraînement garde ses hyperparamètres, ses métriques et le modèle sauvegardé, ce qu'un fichier joblib seul ne garde pas. Côté assistant, il remplace LangSmith pour tracer les conversations sans que rien ne sorte de la machine. Le modèle reste sérialisé avec pickle, donc ne jamais charger un modèle d'origine inconnue. Les données de MLflow (mlruns/) restent hors Git. Le journal JSONL demandé au TP 21 reste nécessaire. Pas de serveur MLflow dans docker-compose pour l'instant : un dossier local suffit pour apprendre l'outil.
- Dépendances ajoutées à requirements.txt (pas encore installées) : langchain, langchain-openai, langgraph pour l'assistant, chromadb, llama-index-core, llama-index-vector-stores-chroma, llama-index-embeddings-ollama pour le RAG, mlflow pour le suivi. ChatOpenAI plutôt que ChatOllama, parce que c'est le même format OpenAI que l'atelier scanner : on passe d'Ollama à un fournisseur en ligne en changeant l'adresse et le nom du modèle.
- Plan du TP 21 : outils search_product, suggest_substitutes et answer_with_sources en placeholders qui respectent les contrats du TP 18 et du TP 19, données inventées signalées comme telles. Pour le RAG, d'abord un placeholder, puis un mini-index LlamaIndex sur quelques documents si le temps le permet. Mémoire courte avec InMemorySaver (un thread_id par conversation). Journalisation simple (chronomètre autour de chaque échange, outils et tokens lus dans les messages, une ligne JSONL par échange) plutôt qu'une classe de callbacks.
- RGPD : une photo d'étiquette peut contenir des données personnelles (visage, ticket, coordonnées GPS dans les EXIF). Avant un envoi chez un fournisseur en ligne, l'utilisateur doit savoir quelle donnée part, chez qui, pour quoi et combien de temps elle est gardée. Sinon, analyse en local avec Ollama.

### Essai des traces MLflow

Agent minimal (create_agent, ChatOpenAI branché sur qwen3:8b dans Ollama, un outil factice), MLflow 3.18 avec mlflow.langchain.autolog().

- Les tokens de chaque appel au modèle sont dans la trace, identiques à usage_metadata (167 et 241, puis 240 et 378), avec le total de l'échange (407 en entrée, 619 en sortie).
- La trace donne la durée de chaque étape : 14,3 s pour l'échange, environ 7 s par appel au modèle, moins de 0,01 s pour l'outil.
- Deux appels au modèle par question avec un outil : le premier demande l'outil, le second rédige la réponse. Le second relit tout l'historique, d'où plus de tokens en entrée.
- MLflow écrit ses traces en arrière-plan : pour les relire aussitôt dans le code, il faut forcer l'écriture (MLFLOW_ENABLE_ASYNC_TRACE_LOGGING=false).
- Avec un stockage SQLite, ajouter mlflow.db au .gitignore.
- qwen3:8b produit beaucoup de tokens de sortie, même pour un simple appel d'outil (il raisonne avant de répondre) : piste pour réduire la latence.

# 24/11/2026 - Corpus du RAG et lecteurs de fichiers (TP 21)

### Décisions

- Corpus du RAG : les pages et documents officiels conseillés (Vie publique, Santé.fr, Santé publique France, recommandations PNNS adultes, avis du HCSP de 2017). Ciqual n'est pas retenu.
- Le tableau des sources (id, titre, éditeur, URL, dates, licence) sera versionné dans docs/ : il sert C1.2 (sources listées) et C5.5 (licences). Trois licences restent à vérifier (Santé.fr, Santé publique France).
- llama-index-readers-file écarté : toutes ses versions récentes imposent pandas<3, ce qui aurait rétrogradé pandas 3.0.5 pour tout le projet (pipeline du bloc 2, pandera). À la place : pypdf pour les PDF et beautifulsoup4 pour les pages web (balise "main" seulement). Deux petites fonctions rendent des "Document" LlamaIndex, qui reste chargé du découpage, de l'indexation dans Chroma et de la recherche.
- pypdf 6.21.4 et beautifulsoup4 4.15.0 installés, aucun conflit (pip check), pandas toujours en 3.0.5.

# 25/11/2026 - Lecture et découpage du corpus, reprise du corpus d'un collègue (TP 21)

### Ce qui a été fait

- Section 3.3 du notebook TP 21 : lecture des 5 documents (pages web avec beautifulsoup4, balise "main" seulement, PDF avec pypdf), un Document LlamaIndex par source avec ses métadonnées (source_id, titre, éditeur, URL, date de consultation, licence). URL, date et licence exclues de la vectorisation.
- Cellule de contrôle du texte extrait : aucune page de PDF vide, mais beaucoup de bruit.
- Section 3.4 : découpage avec SentenceSplitter (chunk_size 512, chunk_overlap 64), 154 morceaux.

### Problèmes constatés

- Bruit dans le texte extrait. En-tête du PDF PNNS répété 61 fois (une fois par page), en-tête du HCSP 9 fois, mots coupés par pypdf ("l eur", "nouv eaux"), sommaire du PNNS avec ses lignes de points, liens et listes d'autres articles dans la balise "main" des pages web ("En bref", "Lire l'article", "version française").
- Corpus déséquilibré : le PNNS fournit 116 morceaux sur 154 (75 %).
- Chevauchement irrégulier : 95 paires de morceaux consécutifs sur 149 se chevauchent. SentenceSplitter ne répète que des phrases entières, et le texte des pages web a beaucoup de lignes sans ponctuation.
- Licence du HCSP : l'avis indique "Cet avis doit être diffusé dans sa totalité, sans ajout ni modification". À prendre en compte avant d'en citer des extraits.

### Décision

- Pas de nettoyage de notre extraction. On reprend le corpus d'un collègue, déjà fourni et correctement découpé. Raisons : nettoyer notre texte demanderait du travail (en-têtes, sommaire, menus, mots coupés) pour refaire ce qui existe déjà dans l'équipe, et un corpus plus fourni et propre donnera une recherche plus fiable que nos 5 documents bruts. Le temps gagné va à l'assistant lui-même (outils, agent, mémoire, journalisation).
- Les sections 3.3 et 3.4 ont servi à comprendre la lecture et le découpage, et à mesurer ce qu'une extraction brute donne (un "avant" chiffré).

### Corpus du collègue (scan du 25/11)

- 26 sources conservées (21 pages Manger Bouger, 1 page Santé publique France, 4 PDF), 407 morceaux propres en fichiers chunk_N.txt, un dossier par source. Le dossier "Non Conservés" (bilans du PNNS 4, rapport Igas) n'est pas à indexer, et un .zip fait doublon.
- Le PNNS 5 (2026-2030) n'était découpé qu'en 2 morceaux, dont un de 184 602 caractères : source retirée du corpus plutôt que redécoupée.
- Pas de chevauchement entre morceaux, et aucune métadonnée dans les fichiers (ni URL, ni date, ni licence) : il faudra le tableau des sources pour citer.
- pypdf et beautifulsoup4 retirés de requirements.txt et de CLAUDE.md. Les cellules 3.3 et 3.4 du notebook restent comme démonstration, avec leurs sorties, mais ne se relancent plus (dépendances et fichiers retirés).

### Stockage de Chroma (C1.2, bloc 2 : acquérir, stocker et analyser des données)

- Phrase pour l'oral (critère "Les différents composants de l'architecture de l'entrepôt de données sont expliqués") : Chroma stocke les textes et les métadonnées dans SQLite, et les vecteurs dans un index HNSW à côté.
- Sur le disque, en mode persistant : un fichier chroma.sqlite3 (collections, textes, métadonnées, identifiants) et un dossier par collection avec les fichiers .bin de l'index HNSW (graphe qui relie chaque vecteur à ses voisins proches, pour une recherche rapide mais approximative).
- Mode persistant (comme SQLite, sans serveur, un seul programme à la fois) pour le notebook. Mode serveur dans docker-compose à envisager au déploiement (J6) si l'API et l'indexation doivent accéder à la base en même temps.

### Avancement du notebook TP 21 (25/11)

- passage au corpus du collègue (25 sources, 405 morceaux) qui est indexé dans Chroma "data/index_rag/". La recherche fonctionne : la question sur la charcuterie trouve deux sources qui donnent la réponse (150 g par semaine).
- Piège noté : le connecteur Chroma de LlamaIndex rend exp(-distance), pas 1 - distance. On recalcule la similarité cosinus avec 1 + log
- Suite du notebook : déplacé dans docs/todo.md le 26/11.

# 26/11/2026 - Fiches produits dans le RAG (TP 21, section 3.7)

### Fait

- Modèle de fiche : "docs/template/product_card_light.md" (le modèle full est rangé à côté, non utilisé). Les accolades portent exactement les noms des colonnes du parquet nettoyé : la requête DuckDB lit ces noms dans le modèle, la requête et le modèle ne peuvent pas se désynchroniser.
- Retirés du modèle : le code-barres et la source. Ils ne portent pas de sens et feraient du bruit dans le vecteur. Ils passent en métadonnées (avec la note et le groupe), exclues de l'embedding.
- Échantillon de 1000 produits avec nom et Nutri-Score, tiré avec une graine ("REPEATABLE (42)"). Piège : le filtre doit être dans une sous-requête, sinon DuckDB tire avant de filtrer (876 produits au lieu de 1000). La graine ne garantit le même tirage que sur le même fichier : "find_input" prend la version datée la plus récente.
- Fiches écrites dans "data/product_card/" (le dossier est vidé avant, il contient exactement ce qui est indexé), puis indexées dans une collection Chroma à part, "fiches_produits", avec des ids stables "fiche:{code}". Environ 30 s à 80 s selon la charge d'Ollama.
- Valeurs manquantes écrites "non renseigné", jamais 0 : l'agent doit distinguer "absent" de "inconnu" (fibres manquantes sur 487 fiches sur 1000).

### Résultats et choix justifiés

- Deux collections séparées : sinon les fiches prendraient la place des documents dans le top 3 (521 000 fiches contre 405 morceaux dans le vrai code), et chaque outil cherche dans un seul type de contenu.
- La note Nutri-Score est à la fois dans le texte (recherche par sens) et en métadonnée (filtre exact "uniquement des produits notés A").
- Test : "spaghettis complets bio" et "yaourt nature" sont bien trouvés (0.76 et 0.66). "une pâte à tartiner moins sucrée" ramène des produits notés E : la similarité compare des sens, pas des nombres. "search_products" devra filtrer par métadonnée ou trier en SQL.

### Phrases pour l'oral (26/11)

- Code-barres : « Le code-barres ne porte pas de sens, donc je l'exclus du vecteur. Je le garde en métadonnée pour retrouver le produit exact. »
- Identifiants : « Un id doit désigner la chose elle-même, pas sa position dans un tableau. C'est pour ça que j'utilise le code-barres et pas le numéro de ligne. »
- Mise à jour : « Chaque fiche a un id stable basé sur le code-barres. Quand un produit change, je remplace seulement sa fiche (upsert), au lieu de tout revectoriser. »
- Modèle de fiche : « Les colonnes sont lues dans le modèle, donc la requête et le modèle ne peuvent pas se désynchroniser. Une faute de frappe dans le modèle fait échouer la requête tout de suite. »
- Injection SQL : « La requête est construite avec une f-string parce qu'un paramètre ne peut pas remplacer un nom de colonne. C'est sans risque ici, car les noms viennent de notre modèle et jamais de l'utilisateur. Les valeurs tapées par l'utilisateur passeront en paramètres. »
- Graine : « La graine donne le même échantillon sur le même fichier. Si le parquet change, l'échantillon change aussi, donc je note le fichier lu à côté des résultats. »
- Deux collections : « Je sépare les collections pour que les fiches ne prennent pas la place des documents dans les résultats, et pour que chaque outil cherche dans un seul type de contenu. »
- Nutri-Score : « La note est dans le texte pour la recherche par sens, et en métadonnée pour pouvoir filtrer exactement. »
- Valeurs manquantes : « Une valeur manquante est écrite "non renseigné" et jamais remplacée par 0, pour que l'agent distingue "absent" de "inconnu". »
- Limite de la similarité : « La similarité compare des sens, pas des nombres. "Moins sucré" ne se trouve pas par similarité, il faut un filtre ou un tri. »
- Recherche et réponse : « Je mesure séparément la recherche et la réponse. La 3.8 vérifie que la bonne source est retrouvée, les scénarios vérifient que l'agent l'utilise sans inventer. »
- Portée de la mesure : « 100 % sur 4 questions ne prouve pas grand-chose. C'est un garde-fou qui signale une baisse si je change le modèle d'embeddings, le découpage ou les fiches. »
- Questions de la mesure : « J'écris chaque question et sa réponse attendue avant de lancer le test. Si je les choisissais après avoir vu les résultats, je ne garderais que celles qui marchent, et la mesure ne mesurerait plus rien. »
- Réponses attendues : « Je n'accepte que les sources qui répondent vraiment à la question posée. Accepter trop de sources gonfle le score. »

### Mesure de la recherche (3.8) et suite

- 3.8 faite : 3 questions par collection, écrites avec leur réponse attendue avant le test. Corpus 1.0, fiches 1.0 (sur "products_clean_20261116.parquet", graine 42). Question sur l'alcool corrigée ("le week-end" retiré, il rendait la limite par jour aussi valable).
- Pas de chaîne de génération séparée : la réponse du modèle sera testée directement avec l'agent (scénarios de la section 7, dans docs/todo.md).
- Chroma et la mémoire : « Chroma tourne sur le processeur et la RAM, pas sur la carte graphique. La VRAM est occupée par les modèles d'Ollama. La mémoire de Chroma dépend du nombre total de vecteurs (environ 4 Ko par vecteur de 1024 nombres), pas du nombre de collections. »
- Deux collections et performances : « Séparer les collections ne coûte presque rien en mémoire. Le vrai gain est la qualité des résultats, la vitesse gagnée est faible. »
- Fiches et drapeaux : « Les fiches viennent du parquet nettoyé, où une valeur manquante reste vide. Elle devient "non renseigné", ce qui revient au drapeau "_missing". Le remplacement par la médiane n'a lieu que dans le pipeline du modèle (SimpleImputer), jamais dans les fichiers : une valeur estimée est acceptable pour entraîner un modèle, pas pour informer un utilisateur. »

### Drapeaux "_missing" redondants (nettoyage C3.2)
- Phrase pour l'oral : « Je ne garde un drapeau que s'il apporte une information qu'un NULL ne donne pas, par exemple une valeur recalculée. Sinon, il fait doublon avec la case vide. »

### Fonctions de recherche (3.9, 26/11)

- "search_docs" et "search_products" rendent le format du TP 19 (id, score en similarité cosinus, texte, métadonnées). "search_products" accepte une note : filtre exact "MetadataFilters" sur "nutriscore_grade".
- Piège constaté : avec un filtre, le retriever rend toujours k résultats, même hors sujet. "un yaourt nature" noté A rend des eaux minérales (score environ 0,5, contre 0,62 à 0,66 pour les vrais yaourts), parce que l'échantillon n'a aucun yaourt noté A.
- Phrase pour l'oral : « Un retriever rend toujours les k plus proches, pas les k bons. Avec un filtre, il peut ne rester que des résultats hors sujet, donc l'agent doit vérifier la pertinence avant de répondre. »
- Noms : "search_docs" et "search_products" renommées "rag_search_docs" et "rag_search_products", pour ne pas confondre avec "search_product" du TP 18, qui interroge la base à partir d'un code-barres ou d'un nom. Le préfixe dit que la recherche se fait par similarité dans Chroma.
- Phrase pour l'oral (appel d'outil) : « L'utilisateur parle librement. C'est le modèle qui transforme sa phrase en appel d'outil avec les bons paramètres, à partir du nom, des paramètres et de la description de l'outil. Avec @tool, la docstring est envoyée au modèle : elle n'a plus seulement un rôle de documentation. »
- Phrase pour l'oral (filtre et résultats hors sujet) : « Le filtre réduit d'abord les candidats aux fiches de la note demandée, puis la recherche prend les plus proches parmi elles. S'il n'existe aucun produit pertinent avec cette note, le retriever rend quand même des fiches, souvent rapprochées par un mot commun ("nature" et "naturelle", "pâte" et "pâtes"), avec un score bas. » Vérifié : 138 fiches notées A sur 1000, aucun yaourt ni aucune pâte à tartiner parmi elles.

### Outil "search_product" (4.1, 26/11)

- Vraie fonction plutôt qu'un placeholder : requête DuckDB sur le parquet nettoyé, au contrat "chercher_produit" du TP 18 (arguments "nom", "code", "limite", résultat "statut", "total", "produits"). Seul le nom de la fonction reste en anglais.
- Testée : Nutella par code (ok), "comte AOP 6 mois" sans accent (ambigu, 19 produits), produit inexistant (introuvable), arguments invalides (erreur rendue, pas d'exception), tentative d'injection SQL (rien trouvé, la valeur passe en paramètre).
- Phrase pour l'oral : « Les arguments écrits par le modèle sont des données non fiables. Je les vérifie avant toute requête, je renvoie une erreur lisible au lieu de lever une exception, et le nom et le code passent en paramètres pour empêcher l'injection SQL. »
- Phrase pour l'oral : « "search_product" cherche par correspondance exacte (code ou nom), "rag_search_products" par similarité de sens. Le premier sert quand l'utilisateur connaît le produit, le second quand il le décrit. »
- Phrase pour l'oral (f-string ou paramètre) : « "nom" et "limite" viennent tous les deux du modèle, donc aucun n'est fiable. "limite" peut aller dans la requête après vérification, parce que sa forme se contrôle complètement (un entier de 1 à 5). "nom" est un texte libre impossible à contrôler, il passe toujours en paramètre. Ce n'est pas l'origine qui décide, c'est la forme. »

### TP 23 : pas d'ORM pour l'API (30/11)

- Décision : pas d'ORM. La fiche produit ("GET /produits/{code}") est lue dans PostgreSQL avec une requête paramétrée psycopg. Le score, les substituts et l'assistant lisent le Parquet, comme le ML (TP 14 à 16) et "search_product".
- Raison : un ORM ne lit que la base, donc il ne servirait qu'à une route sur quatre. Il ajouterait une dépendance et un schéma à maintenir à deux endroits ("create_db.sql" et les classes). Le SQL écrit à la main reste le bon outil ailleurs : DuckDB sur le Parquet ("export_features.py"), même SQL sur les deux moteurs ("run_queries.py"), chargement en masse par COPY.
- Cohérence base et Parquet : les deux viennent du même fichier nettoyé, et l'étape "parquet" rejoue les mêmes contrôles SQL sur les deux. Limites : les contrôles sont globaux (pas ligne par ligne), et il faut relancer "all" pour que tout vienne du même passage.
- Phrase pour l'oral : « PostgreSQL sert à consulter les produits, le Parquet sert à l'analyse et au ML. Je n'ai pas pris d'ORM : une seule route lit la base, et une requête paramétrée suffit. »
- Phrase pour l'oral : « J'écris le SQL à la main parce qu'il tourne sur DuckDB et sur PostgreSQL, ce qu'un ORM ne permet pas. Pour la sécurité, une requête paramétrée suffit : les valeurs venant de l'utilisateur passent toujours en paramètre. »

### TP 23 : lecture d'un produit dans PostgreSQL (30/11)

- "get_product" (brouillon "tp23-fastapi.ipynb", cellule 3) : connexion avec "load_db.connect", jointure entre "products" et "nutrients", code passé en paramètre, ligne rendue en dictionnaire ("dict_row").
- Phrase pour l'oral (LEFT JOIN) : « Avec un JOIN simple, un produit sans ligne de nutriments disparaîtrait sans erreur, et l'API répondrait "introuvable" pour un produit qui existe. Le LEFT JOIN le garde, avec des nutriments vides, et la fiche le signale comme incomplet. »

### TP 23 : routeurs FastAPI (30/11)

- Un routeur ("APIRouter") regroupe les routes d'un même thème, avec un préfixe commun ("prefix") et une section dans Swagger ("tags"). Il est ajouté à l'application par "app.include_router".
- Découpage prévu pour "src/api/" : "main.py" (création de "app", route "/health", ajout des routeurs), "products.py" ("/produits/{code}", "/score", "/substituts"), "assistant.py" ("POST /assistant").
- Pas de routeur dans le brouillon : "include_router" copie les routes au moment de l'appel, donc une route ajoutée ensuite n'arrive pas dans l'application. Dans un notebook relancé dans le désordre, c'est une source de bugs.
- Phrase pour l'oral : « J'ai regroupé les routes par thème avec des routeurs : un pour les produits, un pour l'assistant. Chaque fichier a un seul sujet, et la doc Swagger reprend ce découpage. »

### TP 23 : fonctions métier, outils et routes (01/12)

- Chaque fonction métier est écrite une fois dans "src/" (lecture d'un produit, prédiction du Nutri-Score, substitution, classifieur d'images). L'assistant l'utilise comme outil, l'API l'expose comme route. "POST /assistant" est la seule route qui passe par le LLM.
- Les outils de l'assistant appellent les fonctions Python directement, pas l'API par HTTP (même programme, pas de détour par le réseau).
- Le modèle de ML ne sert que pour un produit sans note connue. Pour la route "/produits/{code}/score" (produit connu), options à trancher à la cellule 9 : note de la base expliquée, ou prédiction exposée à part ("POST /score" avec les valeurs d'une étiquette).
- À prévoir : le TP 24 demande une recherche par nom et l'appli ne parle qu'à l'API, or aucune des quatre routes du TP 23 ne cherche par nom.
- Phrase pour l'oral : « Chaque fonction métier est écrite une fois dans "src/". L'assistant l'utilise comme un outil, l'API l'expose comme une route. L'appli appelle les routes directes pour ce qui est prévisible, et l'assistant pour les questions libres. »

### TP 23 : route du score sans prédiction (01/12)

- Décision : "GET /produits/{code}/score" renvoie la note et le score connus en base ("nutriscore_grade", "nutriscore_score") avec une explication, sans ML. Le produit est connu, prédire sa note n'aurait pas d'intérêt. La prédiction du modèle, pour un produit inconnu, partira peut-être sur une autre route.

### TP 23 : versionnage de l'API (01/12)

- Les routes de "src/api/" seront préfixées par "/v1", écrit une seule fois dans "main.py" ("app.include_router(router, prefix="/v1")"). Les décorateurs des routes ne contiennent pas "v1". L'adresse vient des préfixes, pas des dossiers.
- Pas de dossier "v1/" tant qu'il n'existe pas de v2. Une v2 ne sera publiée que pour un changement qui casse les clients (champ renommé ou supprimé, type changé). Ajouter un champ ou une route n'en demande pas.
- "/health" reste hors versionnage : elle dit si le serveur répond, pas quelle version du contrat il sert.
- Phrase pour l'oral : « Les routes sont préfixées par "/v1". Si je dois un jour renommer ou supprimer un champ, je publie une "/v2" à côté, et les clients existants continuent de fonctionner. Ajouter un champ ne casse rien, donc ne demande pas de nouvelle version. »

### TP 23 : explication du score, suite (01/12)

- Le placeholder reste pour l'instant. À faire : retrouver la méthode de calcul officielle du Nutri-Score (points par nutriment), pour que l'explication s'appuie sur elle plutôt que sur des seuils choisis à la main. Piste écartée pour le moment : les seuils des feux tricolores britanniques (Food Standards Agency), simples mais différents du calcul du Nutri-Score.
- Pour la vraie version : ajouter "p.nutriscore_score" à "PRODUCT_QUERY" et réutiliser "get_product", avec la même gestion du 404 et du 503 que "GET /produits/{code}", plutôt qu'une deuxième requête.

### TP 23 : codes-barres hors norme découverts par l'API (01/12)

- Constat fait en écrivant la contrainte sur le code de "GET /produits/{code}" : le motif de la norme GS1 ("^\d{8,14}$", codes de 8 à 14 chiffres) rendait 3 497 produits de la base inaccessibles (réponse 422). Ils ont un code de 6 chiffres (2 produits) ou de 15 à 32 chiffres (3 495 produits) : EAN-13 suivis de chiffres en trop, codes internes de magasins ou de grossistes. Tous les codes ne contiennent que des chiffres.
- Cause : aucune règle du nettoyage ne contrôle le format du code-barres. Seuls sont vérifiés le code vide, les espaces autour et l'unicité (nettoyage, pandera, contrainte "ck_products_code"). C'est un oubli du bloc 2.
- En attendant la décision (écarter ces lignes au nettoyage ou les garder en le justifiant), le brouillon de l'API accepte de 1 à 32 chiffres ("^\d{1,32}$") pour que tout le catalogue reste accessible. Tâche ajoutée en urgent dans "docs/todo.md".
- Phrase pour l'oral : « C'est en écrivant la validation du code dans l'API que j'ai vu que mon nettoyage ne contrôlait pas le format des codes-barres. J'ai mesuré l'écart, 0,7 % du catalogue, puis j'ai dû décider de les écarter ou de les garder en le justifiant. Une couche en aval peut révéler une faille de la couche en amont. »

### TP 23 : schéma de réponse d'une route (01/12)

- "response_model" vérifie la sortie, pas l'entrée. Si la fonction renvoie autre chose que ce qu'il annonce, FastAPI répond 500 : la faute est au serveur, le client ne reçoit pas de données fausses.
- Pour une liste, on écrit "response_model=list[Substitute]" : FastAPI vérifie que c'est une liste, puis contrôle chaque élément.
- Il retire aussi les champs non déclarés (par exemple une distance de calcul interne) et publie le schéma dans "/openapi.json" et Swagger.
- Phrase pour l'oral : « Le schéma de réponse est un contrat. Il est publié dans la documentation pour que l'application cliente sache quoi attendre, et il est vérifié à chaque appel. Si mon code ne le respecte pas, l'API renvoie une erreur 500 plutôt que d'envoyer des données que le client ne saurait pas lire. »

### TP 23 : GET pour la fiche, POST pour l'assistant (01/12)

- GET ne doit rien changer côté serveur et doit pouvoir être rejoué à l'identique. Le navigateur ou un serveur intermédiaire peut le rejouer ou le mettre en cache sans prévenir.
- Lire une fiche par son code-barres respecte ces conditions : identifiant court, ressource existante, même réponse à chaque fois. C'est un GET.
- Poser une question à l'assistant ne les respecte pas : la conversation est ajoutée à la mémoire du fil ("thread_id"), le LLM est appelé (temps, coût) et sa réponse varie. La question est aussi du texte libre, parfois long ou personnel, qui n'a pas sa place dans l'adresse (longueur limitée, journaux des serveurs, historique du navigateur). C'est un POST, avec la question dans le corps de la requête.
- FastAPI vérifie le corps avec le schéma "AssistantQuestion" avant d'appeler la fonction : un corps incomplet donne un 422, même si l'assistant est en panne (503).
- Phrase pour l'oral : « J'utilise GET pour lire une fiche, parce que la lecture ne change rien et se répète à l'identique. J'utilise POST pour l'assistant, parce que chaque question modifie la mémoire de la conversation et que le texte libre n'a pas sa place dans l'adresse. »

### TP 23 : route directe ou assistant (01/12)

- Une fiche scannée peut être obtenue par "GET /produits/{code}" ou par "POST /assistant" (qui aura un outil de lecture des fiches). La route directe est le bon choix.
- Elle est plus rapide (une requête SQL sur la clé primaire, contre plusieurs secondes de LLM), exacte (valeurs de la base vérifiées par "response_model", alors qu'un LLM peut arrondir ou inventer un chiffre), structurée (champs séparés que l'application place où elle veut) et indépendante du LLM (Ollama arrêté donne un 503 sur l'assistant, pas sur la fiche).
- L'assistant sert aux demandes floues ou combinées : « pourquoi », « propose-moi mieux », « combien par semaine ».
- Phrase pour l'oral : « Une demande précise passe par une route directe, rapide et exacte. L'assistant sert aux questions libres. Il utilise les mêmes fonctions, mais il est plus lent et peut reformuler. »

### TP 23 : tests de l'API (01/12)

- Brouillon dans la cellule 13 du notebook : une fonction "test_..." par cas, au format pytest, avec un cas nominal et au moins un cas d'erreur par route. Les 11 tests passent sur la vraie base.
- On vérifie le contenu, pas seulement le code HTTP : un 200 peut renvoyer le mauvais produit.
- Un test qui modifie un état (le drapeau de l'assistant) le remet en place dans un bloc "finally", sinon un échec ferait échouer les tests suivants pour une mauvaise raison. Dans pytest, "monkeypatch" s'en chargera.
- Reste à faire dans pytest : le 503 de la fiche (remplacer "get_product" par une fonction qui lève "psycopg.OperationalError"), et des tests qui ne dépendent pas de Docker pour la CI.
- Phrase pour l'oral : « Un 200 prouve que la route répond, pas qu'elle répond juste. Mes tests vérifient aussi le contenu, et chaque test remet en état ce qu'il a modifié pour rester indépendant des autres. »

### TP 23 : latence des routes (01/12)

- Mesure dans la cellule 14 : 50 appels par route avec TestClient (sans réseau), médiane et P95 (95e centile, la durée sous laquelle tombent 95 % des appels).
- Fiche produit : environ 31 ms de médiane, contre environ 3 ms pour les routes placeholders. La recherche par code dans PostgreSQL prend environ 1,3 ms sur une connexion déjà ouverte, contre environ 24 ms quand "get_product" ouvre une nouvelle connexion à chaque appel. L'ouverture de la connexion coûte donc presque tout.
- DuckDB sur le Parquet nettoyé : environ 22 ms, parce qu'il parcourt le fichier faute d'index. PostgreSQL trouve la ligne par l'index de la clé primaire. Cela confirme le choix de PostgreSQL pour lire une fiche.
- Piste pour "src/api/" : garder les connexions ouvertes avec un pool (psycopg_pool), à justifier comme nouvelle dépendance. La latence de l'assistant n'est pas encore mesurable (placeholder), ce sera la route lente en production.
- Phrase pour l'oral : « J'ai mesuré qu'une lecture par code prend environ 1 ms dans PostgreSQL, mais que l'ouverture de la connexion en coûte plus de 20. C'est la connexion qu'il faut optimiser, pas la requête. »

### Organisation de l'API : inspiration "pixel_assistant" (02/12)

- Modèle retenu pour "src/api/" : une route reçoit la requête, appelle une fonction de "src/" et renvoie un schéma Pydantic. Pas de logique métier dans la route.
- Raisons : la même fonction sert à la route et à l'outil de l'assistant (pas de copie), elle se teste sans lancer l'API, et changer de framework web ne toucherait que la couche des routes.
- Le modèle et les ressources lourdes se chargent une seule fois au démarrage ("lifespan"), pour le même principe que la connexion PostgreSQL mesurée la veille : on paie le coût d'ouverture une fois, pas à chaque requête.
- Écarté pour rester simple : authentification JWT et rôles, ORM (SQLModel), hiérarchie d'erreurs maison, middleware de latence, streaming SSE.
- Phrase pour l'oral : « Mes routes ne font que recevoir, appeler une fonction et renvoyer. La logique est dans "src/", ce qui me permet de la tester sans serveur et de la réutiliser telle quelle dans les outils de l'assistant. »

### PostgreSQL ou Parquet : un outil par type d'accès (02/12)

- "get_product" (lecture par code dans PostgreSQL) et "search_product" (recherche par nom ou code dans le Parquet avec DuckDB, TP 21) ne font pas la même chose. Garder seulement la recherche par code ferait perdre la recherche par nom, dont l'assistant a besoin.
- Piste en cours : une seule source pour l'API (PostgreSQL), avec une fonction par code et une par nom. À vérifier : l'extension "unaccent" de PostgreSQL remplace "strip_accents" de DuckDB.
- La mesure du 01/12 ne vaut que pour la recherche par code (index de la clé primaire). Une recherche "LIKE '%...%'" n'utilise pas cet index : pas de conclusion sur la latence par nom sans nouvelle mesure.
- Le Parquet reste utile : export daté des features avec split figé pour le bloc 3 ("export_features.py"), requêtes analytiques sur beaucoup de lignes (benchmark, contrôles).
- Phrase pour l'oral : « J'utilise PostgreSQL pour lire une fiche par son code, parce que l'index la trouve en une milliseconde. J'utilise le Parquet avec DuckDB pour les calculs sur tout le catalogue et pour figer les données d'entraînement. Ce n'est pas l'un ou l'autre, c'est le bon outil pour chaque type d'accès. »

### Modèle en service : produits nouveaux et dérive des données (02/12)

- Un produit absent de l'entraînement n'est pas un problème en soi : le jeu de test sert justement à vérifier que le modèle généralise à des produits jamais vus.
- Le vrai risque est la dérive des données ("data drift") : les recettes changent (moins de sucre, de sel), ou la règle du Nutri-Score elle-même est révisée (dates à vérifier avant de les citer). Le modèle prédit alors selon un état du monde dépassé.
- Le score de test ne peut pas détecter cette dérive : il est tiré du même export que l'entraînement, donc du même moment.
- Pour la détecter : comparer les statistiques des features d'un nouvel export à celles de l'export d'entraînement (DuckDB suffit), ou réévaluer le modèle sur un export récent dont on connaît les vrais grades.
- Autre risque propre à l'API : le modèle apprend sur le Parquet mais lira des fiches PostgreSQL. Les features doivent être les mêmes colonnes, nettoyées de la même façon, dans le même ordre.
- À garder avec le modèle : nom et date de l'export, liste ordonnée des features, hyperparamètres, métriques de test, graine du split. MLflow est prévu pour ça, mais "src/ml/modeling.py" n'enregistre encore qu'un fichier joblib. Idée : "/health" renvoie la date des données du modèle chargé.
- Phrase pour l'oral : « Mon score de test prouve que le modèle généralise à des produits inconnus de la même époque, pas qu'il restera bon dans un an. Je garde avec le modèle la date de ses données d'entraînement, pour pouvoir comparer avec les nouveaux exports et décider quand le réentraîner. »

### Simplification de "missing_strategy" (03/12)

- L'ancienne règle 11 lisait un petit langage de décisions : "flag", "keep", "constant:valeur", "drop_column", "median_by_group", "mode", combinables avec "+". Seul "flag" agissait vraiment. "median_by_group" et "mode" ne faisaient rien, "constant" et "drop_column" ne servaient jamais.
- Remplacée par une liste "FLAG_COLUMNS" et une boucle for qui pose un drapeau "colonne_missing" sans remplir la valeur. Même résultat sur les données, 11 drapeaux comme avant.
- Tests adaptés dans "tests/test_cleaning.py" : les tests du vocabulaire sont retirés, et un test vérifie qu'un drapeau déjà posé est gardé.
- Reste à mettre à jour : "docs/data/strategie_manquants.md", "docs/data/tableau_regles_metiers.md", "docs/todo.md", puis régénérer "docs/data/rapport_nettoyage.md" avec --docs.
- Phrase pour l'oral : "Au nettoyage, je signale les manquants par un drapeau mais je ne les remplis pas. Le remplissage par la médiane apprend quelque chose des données, il se fait donc dans le pipeline scikit-learn, après le split, pour ne rien apprendre du jeu de test."

### Simplification de "clean" (03/12)

- L'ancienne version utilisait une fonction imbriquée "run" avec "nonlocal df" pour enchaîner les règles. Elle marchait, mais elle cachait la mise à jour de "df" et demandait d'expliquer fermeture et "nonlocal".
- Remplacée par deux listes, "RULES_BEFORE_RANGES" et "RULES_AFTER_RANGES", et trois boucles for. Le bornage a sa propre boucle sur "RANGES", car "neutralize_range" prend une colonne et ses bornes en plus. L'ordre des règles est inchangé.
- Phrase pour l'oral : "Mes règles ont toutes la même signature, elles prennent un DataFrame et renvoient le DataFrame nettoyé avec un compte rendu. Je peux donc les ranger dans une liste et les appeler dans une boucle, dans l'ordre où elles doivent s'appliquer."

### Fin du refactor de "cleaning" : ce qui reste à faire (03/12)

- Docs mises à jour pour le nouveau "missing_strategy" : "docs/data/strategie_manquants.md", "docs/data/tableau_regles_metiers.md" et "docs/todo.md". L'entrée du 26/11 qui cite "DEFAULT_MISSING_STRATEGY" est laissée telle quelle, c'est l'historique.
- À faire : régénérer "docs/data/rapport_nettoyage.md" avec "python -m nutriscope.pipeline clean --docs". Le détail de la règle 11 n'affichera plus que "flags_set = 11", au lieu de "constants_filled", "deferred" et "columns_dropped".
- À faire, audit point 3 : préparer un exemple chiffré de "fix_inconsistent_energy", une ligne avant et après chaque passe, pour expliquer à l'oral pourquoi la règle est idempotente et le rôle de "_effective_kcal".
- À faire, audit point 4 : rendre plus lisibles deux tournures. "_capitalize_first_letter" combine une regex et une lambda. "drop_unclassifiable" utilise "hasattr(x, "__len__")" pour repérer les listes vides.

### Drapeaux redondants retirés (03/12)

- "FLAG_COLUMNS" ne contient plus que "saturated_fat_100g", et "handle_allergens_unknown" ne pose plus "allergens_missing". Il reste trois drapeaux, tous stockés en base : "grade_not_applicable", "saturated_fat_100g_missing" et "energy_kcal_100g_missing".
- Raison : les 11 drapeaux retirés valaient exactement "colonne IS NULL", aucune règle ne remplissant ces colonnes ensuite. Personne ne les lisait, ni la base, ni l'export des features, ni l'application. Le modèle crée son propre indicateur avec "SimpleImputer(add_indicator=True)". Pour les allergènes, NA et chaîne vide portent déjà la différence entre inconnu et aucun allergène déclaré.
- Mis à jour : tests de "cleaning" et de "convert_parquet", commentaire de "sql/create_db.sql", "strategie_manquants.md", "tableau_regles_metiers.md", tâche cochée dans "todo.md". Le rapport de nettoyage, à régénérer, listera 3 colonnes ajoutées au lieu de 14.
- Phrase pour l'oral : "Je ne garde un drapeau que s'il conserve une information qu'on perdrait sans lui, parce que la valeur est remplie ou effacée ensuite. Un drapeau qui vaut exactement IS NULL ne dit rien de plus que la colonne."
- À faire, remplace la commande notée plus haut : relancer tout le pipeline avec "python -m nutriscope.pipeline all --docs", pour que le nettoyé, la base, le Parquet et l'export repartent tous du nouveau nettoyage. Cette commande régénère aussi "rapport_nettoyage.md" et "controle.md". La règle 11 y affichera "flags_set = 1", et non 11.
- Décision : la relance "all --docs" attend la fin des refactors des autres fichiers, "pipeline.py" et "modeling.py". Une seule relance à la fin, au lieu d'une par refactor. D'ici là, les rapports de "docs/data/" décrivent l'ancien nettoyage.

# 06/12/2026 - Revue de src/ml et de check_no_leak

### Décisions

- check_no_leak lève une ValueError dès qu'une colonne interdite est dans les données d'entrée, même si le pipeline ne la lit pas. C'est voulu, parce qu'une colonne comme nutriscore_score donnerait la réponse au modèle et ferait monter le F1 vers 0,994 sans que le modèle ait appris quoi que ce soit.
- Le contrôle porte aussi sur le pipeline construit, pas seulement sur la liste FEATURES, parce que les deux peuvent diverger si on ajoute une colonne dans le pipeline sans passer par la liste.

### À reprendre

- Limite du garde-fou : une colonne ajoutée ailleurs que par nom dans un ColumnTransformer, par exemple dans add_derived_features, ne serait pas vue. Le contrôle sur X couvre le cas principal.
- Complexité : _column_transformers est récursive et difficile à défendre à l'oral. Piste : lire directement les étapes du pipeline, dont la structure est fixe, puis faire relire la réécriture.

# 06/12/2026 - TP 15 Boosting, réglage et ADR du modèle

### Synthèse

HistGradientBoosting réglé avec Optuna retenu : 0,9548 de F1 macro sur le test, contre 0,9326 pour XGBoost par défaut. Détail de la décision dans docs/decisions/ADR-001-modele-nutriscore.md.

### Décisions

- Point de contrôle 1 validé : les modèles du TP 14 réentraînés retrouvent leurs chiffres à 0,0002 près, la préparation n'a pas bougé.
- HistGradientBoosting choisi pour le réglage, parce qu'il est le plus rapide des boosters et qu'il a un arrêt précoce intégré. XGBoost était meilleur par défaut, mais trop lent à régler.
- Critère de la recherche Optuna : F1 macro sans jumeau sur 3 plis, pour récompenser la généralisation et non la mémorisation.
- Gain du réglage sur 5 plis : de 0,9203 à 0,9501 de F1 macro, soit 0,030, plus de deux fois l'écart-type des plis.
- Test regardé une seule fois pour les 6 modèles, écart maximal entre validation croisée et test de 0,0055.

### Constats

- Budget Optuna dépassé : 21,5 min annoncées 15, garde-fou de 20 min atteint après 12 essais. Le train est 15 fois plus gros que l'échantillon de l'énoncé et les arbres réglés sont plus grands.
- Sur le test, 3,8 % d'erreurs dont 81,6 % à un seul cran. Le grade b est le plus difficile, avec un rappel de 0,91.
- Le rayon boissons est le plus mal prédit, avec 0,78 de F1 macro. Le rayon boissons alcoolisées n'a que 7 produits.
- Sur 5 produits diagnostiqués, 2 sont des limites du modèle près d'un seuil et 3 viennent d'une règle métier absente, pour les boissons, le fromage et les matières grasses.
- Les commentaires du notebook ont été recontrôlés contre les sorties des cellules et 5 d'entre eux corrigés.

### À reprendre

- Écrire la note de limites : docs/ml/limites_nutriscore.md.
- Exclure les boissons alcoolisées au prochain export.
- Tester des features dédiées : boisson, fromage, énergie provenant des saturés.
- catboost n'est pas installé, il n'a donc pas été comparé.
- Cellules 4 et 22 du notebook : le replace de la virgule touche aussi la virgule de la phrase.
- Cellule 42 : vérifier le 153 kJ sur la fiche Open Food Facts.
- Les temps de la cellule de l'ADR changent à chaque exécution, les chiffres de l'ADR sont ceux de la dernière sortie.

# 07/12/2026 - Sauvegarde du modèle retenu et prédiction d'un produit

### Décisions

- Le HistGradientBoosting réglé est sauvegardé avec joblib dans "models/nutriscore_hgb.joblib", un chemin fixe versionné dans Git. MLflow garde les réglages et les métriques, et note le chemin du fichier dans le run du modèle retenu.
- Option écartée : sauvegarder le modèle dans MLflow avec "mlflow.sklearn.log_model". L'API aurait dû retrouver l'identifiant du run et dépendre de MLflow. Le script supprime aussi "mlflow.db" à chaque lancement, sans supprimer les artefacts.
- Seul le modèle retenu est sauvegardé. Ses 27 Mo restent sous la limite de 50 Mo du TP 15, la forêt aléatoire en ferait 883.
- Le modèle sauvegardé est celui entraîné sur le train seul, c'est exactement celui dont l'ADR-001 donne les chiffres.
- "src/ml/predict.py" : "load_model" charge le fichier une seule fois, "predict_grade" prend un produit en dictionnaire et renvoie une lettre. Une feature absente devient une valeur manquante, remplacée par la médiane du train dans le pipeline.
- Doublon de "mlflow" retiré de "requirements.txt", "xgboost" ajouté au tableau de la stack dans CLAUDE.md.

### À reprendre

- Lancer "python -m scripts.log_models_mlflow" pour produire le fichier, vérifier sa taille et le commiter.

### Phrases pour l'oral

- "Je sauvegarde tout le pipeline, préparation comprise, pour que les données soient transformées de la même façon à l'entraînement et en production."
- "Le modèle est un fichier joblib à un chemin fixe, que l'API charge une fois au démarrage. MLflow note ce chemin dans le run, ce qui me permet de dire avec quels réglages et quelles données il a été obtenu."
- "joblib repose sur pickle, qui peut exécuter du code au chargement. Je ne charge que mes propres modèles, avec la version de scikit-learn figée dans requirements.txt."
- "La médiane est apprise sur le train seulement, mais appliquée à toutes les données, y compris en production. L'indicateur de manquant garde l'information que la valeur était absente."
- "Je n'apprends la médiane que sur le train, sinon les valeurs du test participeraient à la préparation et mon score de test serait trop optimiste. C'est une fuite de données."
- "Je ne prédis que pour les produits qui remplissent les mêmes conditions que mes données d'entraînement. Les 7 nutriments obligatoires n'ont jamais manqué dans le train, donc je refuse de prédire s'il en manque un, plutôt que de renvoyer une note inventée."

### À reprendre, suite

- "predict_grade" accepte un produit sans l'un des 7 nutriments obligatoires et le remplace par la médiane, sans indicateur, puisque ces colonnes ne manquent jamais dans le train. À corriger : lever ValueError si l'un d'eux manque, avec un test.
- Fait le 07/12 : "predict_grade" lève ValueError si l'un des 7 nutriments obligatoires est absent ou vaut None, avec deux tests. Raison concrète : le règlement INCO impose ces 7 valeurs sur l'étiquette, mais un scan peut échouer, une photo floue ou le mauvais côté de l'emballage. L'application pourra demander de reprendre la photo au lieu d'afficher une note inventée.
- "J'écris "is None" et pas "not", parce que 0 g de sucre est une vraie valeur et ne doit pas être confondu avec une valeur absente."
- Le script sera lancé depuis la machine personnelle : celle de la formation n'a pas le même "food.parquet" ni le même export de features. Vérifier que l'export est bien celui de l'ADR-001, 459 558 produits, sinon les chiffres du run ne correspondront plus à l'ADR.

### Ordre des opérations avant de commiter le modèle (07/12)

- Le modèle sauvegardé dépend de l'export. Deux étapes en attente vont produire un nouvel export, avec d'autres produits et un autre split : la décision sur les codes-barres hors norme et la relance "python -m nutriscope.pipeline all --docs".
- Ordre retenu : décider pour les codes-barres, relancer le pipeline, nouvel export, puis "python -m scripts.log_models_mlflow" avec les réglages Optuna déjà trouvés, sans refaire la recherche. Mettre à jour les chiffres de l'ADR-001, et seulement ensuite commiter "models/nutriscore_hgb.joblib".
- D'ici là, le script peut être lancé pour vérifier que tout fonctionne, mais le fichier n'est pas commité. Raison : chaque version d'un fichier de 27 Mo reste dans l'historique Git, et un modèle commité trop tôt ne correspondrait plus à l'ADR.

### TP 21 : "substituer" en placeholder (07/12)

- Le TP 16, qui doit fournir la substitution, n'est pas encore fait. L'outil "substituer" sera donc un placeholder dans l'agent du TP 21.
- Il garde la signature et la forme de résultat prévues, et rend un statut explicite "non disponible" au lieu d'une fausse proposition. L'agent peut ainsi dire qu'il ne sait pas encore proposer mieux, sans rien inventer.
- Le scénario "propose mieux" sera rejoué quand le TP 16 sera fait.
- Phrase pour l'oral : "J'ai branché la substitution sous forme de placeholder pour construire et tester l'agent sans attendre le TP 16. Il renvoie un statut clair, l'agent n'invente donc pas de produit."

### TP 21 : produit ambigu (07/12)

- Quand "search_product" rend le statut "ambigu", l'agent montre les produits trouvés et demande à l'utilisateur lequel il veut. Il ne choisit pas à sa place.
- Il signale aussi le total, car seuls les premiers résultats sont rendus, par exemple 3 sur 19 pour "comte AOP 6 mois".
- Consigne à écrire dans le prompt système de l'agent.
- Phrase pour l'oral : "Quand plusieurs produits correspondent, l'assistant les propose et demande de préciser. Choisir au hasard donnerait une réponse juste sur le mauvais produit."

# 07/12/2026 et 08/12/2026 - Agent de l'assistant (TP 21, sections 4 à 6)

### Déclaration des outils (07/12)

- Quatre outils déclarés avec "@tool" : "search_product", "suggest_substitutes" en placeholder, "rag_search_docs" et "rag_search_products". Chaque outil est une petite fonction qui appelle la fonction déjà testée, la logique reste à un seul endroit.
- Le modèle voit le nom, la docstring et les arguments typés de chaque outil. Les docstrings des outils sont donc écrites pour le modèle : quand utiliser l'outil, comment remplir chaque argument.
- Un argument mal rempli ne fait pas planter l'outil. Par exemple "A ou B" dans "grade" ne correspond à aucune note et rend une liste vide, et l'agent conclut à tort qu'aucun produit n'existe.
- Phrase pour l'oral : "Les docstrings de mes outils sont des consignes pour le modèle. C'est en les lisant qu'il choisit l'outil et remplit les arguments."

### Agent, mémoire courte et limite d'étapes (07/12)

- "create_agent" assemble le modèle, les outils et le prompt système. Il rend un graphe LangGraph, "CompiledStateGraph" : une étape modèle, une étape outils, et la liste des messages qui circule entre les deux. L'agent s'arrête quand le modèle répond sans demander d'outil.
- "InMemorySaver" garde l'historique de chaque "thread_id", en RAM. Recréer l'agent recrée une mémoire vide.
- "recursion_limit" se passe à l'appel, dans la config, pas à "create_agent". La valeur par défaut de la version installée est 10 007, autant dire aucune protection. Fixée à 10 : un appel d'outil coûte 2 étapes, le scénario le plus long en compte environ 7.
- Phrase pour l'oral : "La boucle de l'agent est un graphe : le modèle choisit un outil, l'outil s'exécute, le modèle relit. J'ai limité cette boucle à 10 étapes pour qu'un agent qui boucle s'arrête."

### Écarts de l'agent et corrections du prompt (07/12)

- Détail dans les sections 5.3 et 5.4 du notebook.
- Cellule relancée sans recréer l'agent : l'historique contenait déjà le résultat de "search_product", et l'agent l'a réutilisé sans rappeler l'outil. Ce résultat était ambigu, 157 produits dont 3 biscuits rendus : l'agent a répondu sur la pâte à tartiner avec les valeurs de biscuits, et ajouté des affirmations sans source.
- Ce cas arrive en vrai : dans l'API, le "thread_id" reste le même toute la conversation, et l'utilisateur peut reposer une question.
- Prompt corrigé avec des règles d'action plutôt que des interdits. Les règles d'action sont mieux suivies, mais chaque version en fait oublier d'autres : appel du mauvais outil, Nutri-Score "C, D ou E" inventé, adresse de source fausse.
- Trois hypothèses, non vérifiées : modèle de 8 milliards de paramètres trop petit, consignes contradictoires entre le prompt et la docstring de "rag_search_docs", réponses d'Ollama non reproductibles. Test prévu : chaque scénario lancé 3 fois, décompte des règles respectées dans le journal JSONL.
- Leçon : toujours vérifier les chiffres de l'agent contre la base. Une réponse bien rédigée peut être fausse.
- Phrase pour l'oral : "J'ai détecté que l'agent mélangeait des produits en comparant ses chiffres à la base. J'ai corrigé le prompt, puis j'ai formulé des hypothèses sur les écarts restants au lieu de conclure sur un seul essai."

# 07/12/2026 - TP 16 Segmentation et substitution, préparation

### Constats

- La règle "bio d'abord" du moteur de substitution a besoin de "labels_tags". Cette colonne existe dans la source "data/food.parquet", sous le même nom et déjà sous forme de liste. Elle n'est pas dans "SELECT_SQL" de "src/extract.py", donc aucun parquet en aval ne l'a.
- Environ 145 000 produits vendus en France portent une étiquette bio dans la source, sur 1,25 million.
- "src/substitution.py" et "tests/test_substitution.py" ne sont pas fournis, ils seront à écrire.

### Décisions

- Ajouter "labels_tags" au pipeline plutôt que de le joindre seulement dans le notebook, parce que "suggest_substitutes" servira à l'API du TP 23 et devra trouver l'information dans les données du projet.
- Fichiers à reprendre : "SELECT_SQL" et "COLUMNS" dans "extract.py", "schema.py", "convert_parquet.py" et leurs tests, puis relancer le pipeline.
- Profiter de cette reprise pour exclure les boissons alcoolisées, comme prévu au TP 15.
- Les boissons alcoolisées seront exclues dès "convert_parquet.py", pour qu'elles disparaissent de tous les parquets en aval, export du modèle compris. Le filtre réutilisera la constante "ALCOHOL_GROUP" de "src/cleaning.py" au lieu de réécrire le texte du tag.
- Les boissons alcoolisées restent dans PostgreSQL. Si un utilisateur scanne une bouteille, l'API pourra répondre que le produit n'est pas concerné par le Nutri-Score, au lieu de répondre qu'il n'existe pas. Elles ne sortent qu'à partir des parquets, qui servent au modèle et à la substitution.
- Chiffres du nettoyage du 16/11 : 4 779 boissons alcoolisées, dont 4 716 marquées "grade_not_applicable" et 52 avec une note, sans doute des erreurs de saisie.

### Journalisation (07/12 et 08/12)

- Journal JSONL dans "data/assistant_log.jsonl" : une ligne par échange avec la question, les outils appelés et leurs arguments, la latence, les tokens, la réponse et l'identifiant de la trace MLflow. Premier essai : 22,8 s et 3 301 tokens en entrée pour une question avec un outil.
- Traces MLflow avec "mlflow.langchain.autolog()", écriture forcée tout de suite.
- Décision du 08/12 : les traces vont au serveur MLflow du docker-compose, donc dans la même base que les modèles, "mlflow/mlflow.db", dans l'expérience "nutriscope-assistant". Un serveur MLflow ne lit qu'une base, une base séparée demandait un second service dans le docker-compose, jugé trop complexe.
- Contrepartie : cette base est commitée et les traces contiennent les conversations entières. Surveiller sa taille et supprimer les traces de test depuis l'interface, jamais le fichier, qui garde aussi les runs des modèles cités par l'ADR-001.
- Phrase pour l'oral : "Chaque échange laisse une ligne JSONL facile à compter, et une trace MLflow détaillée étape par étape. Les deux sont reliées par l'identifiant de la trace."

### Traces de l'assistant et script des modèles (08/12)

- "scripts/log_models_mlflow.py" supprime "mlflow/mlflow.db" à chaque lancement pour repartir d'une base vide. Depuis que les traces de l'assistant vont dans cette base, le script les efface aussi.
- Perte acceptée : les traces servent à déboguer un échange, pas à être conservées. Le journal JSONL, hors de cette base, garde l'essentiel de chaque échange.

# 08/12/2026 - Le RAG passe dans le code principal (branche feat/rag)

### Découpage de "src/rag/"

- Trois modules, séparés selon le moment où ils tournent. "product_cards.py" écrit les fiches produits quand le parquet nettoyé change. "indexing.py" vectorise le corpus et les fiches dans Chroma quand ils changent. "search.py" rouvre la base et cherche, à chaque question.
- Un seul module écrit dans la base, "indexing.py". "search.py" ne fait que lire : il rouvre les collections avec "get_collection" et "from_vector_store", sans rien revectoriser. Dans le notebook, relancer la cellule de stockage supprimait et refaisait toute la base.
- Le modèle d'embeddings est défini une seule fois, dans "indexing.py", et "search.py" l'importe. Avec deux modèles différents, Chroma lève une erreur de dimension, ou pire, rend des résultats faux sans prévenir si les dimensions sont égales.
- Le modèle est passé en argument à LlamaIndex, et non par la variable globale "Settings", pour que la dépendance soit visible.
- Les index s'ouvrent une fois au démarrage et sont passés en argument aux fonctions de recherche, comme "load_model" pour le modèle de ML. Ouvrir la base à chaque question coûterait du temps à chaque réponse.
- Les fiches font foi : "indexing.py" relit les fiches présentes dans le dossier et va chercher leur note dans le parquet.
- Le score rendu par le connecteur Chroma est exp(-distance). "to_result" le reconvertit en similarité cosinus, l'échelle de toutes les mesures du projet.

### Tests

- Trois fichiers de tests, un par module, comme le reste de "tests/". Sept tests sans Ollama ni base Chroma : fiches, valeurs manquantes, lecture du corpus, conversion du score.
- La recherche réelle demande Ollama et la base, elle est vérifiée à la main : mêmes scores que dans le notebook.

### Phrases pour l'oral

- "Un seul module écrit dans la base vectorielle, les autres la lisent. La vectorisation se fait une fois, la recherche à chaque question."
- "Les documents et les questions sont vectorisés par le même modèle, défini à un seul endroit. Sinon, les distances n'ont plus de sens."
- "Une valeur manquante devient non renseigné dans la fiche, jamais 0, pour que l'assistant ne l'invente pas."

# 08/12/2026 - L'assistant passe dans le code principal (branche feat/assistant)

### Découpage

- "src/products.py" contient "search_product". Il est à la racine de "src/" parce que deux briques l'utilisent : l'assistant et la route "GET /produits/{code}" de l'API du TP 23. Une seule fonction garantit la même fiche pour le même produit.
- "src/substitution.py" contient le placeholder "suggest_substitutes". Fichier à part parce que le TP 16 demande ce module avec ses tests, et que le moteur sera d'une autre nature qu'une requête SQL. La signature et la forme du résultat sont déjà les bonnes, l'assistant et l'API n'auront pas à changer.
- "src/assistant/tools.py" : "make_tools" reçoit le parquet et les deux index, et définit les 4 outils à l'intérieur. Chaque outil garde accès à ces valeurs, c'est une fermeture. Le modèle ne voit pas ces arguments et ne peut pas les changer, et un test peut passer un petit parquet.
- "src/assistant/agent.py" : "make_agent", "start_tracing", "ask" et une discussion en console. "ask" ne fait plus d'affichage, elle rend la ligne du journal, que l'API pourra renvoyer telle quelle. Rien ne contacte Ollama ni MLflow à l'import, pour que les tests passent en CI.
- "from __future__ import annotations" retiré des nouveaux fichiers : le projet exige Python 3.12, elle ne sert à rien. Elle reste utile dans "src/utils.py", avec "TYPE_CHECKING", pour annoter avec "pd.Series" sans charger pandas.

### Tests

- 10 tests sans Ollama ni Chroma : recherche d'un produit sur un petit parquet, arguments vus par le modèle, outils qui rendent le même résultat que leurs fonctions, agent créé avec ses 4 outils.
- Les réponses de l'agent dépendent du modèle, elles sont vérifiées par un test réel.

### Test réel

- Fiches : 1000 écrites en 1,5 s. Indexation : 405 morceaux du corpus en 16 s, 1000 fiches en 31 s, 52 s au total. Au même rythme, les 458 409 produits du catalogue demanderaient environ 4 h.
- Premier lancement bloqué sans message : le conteneur MLflow n'était pas démarré, et "set_experiment" réessaie longtemps avant d'abandonner. À prévoir pour l'API : un message clair quand MLflow ou Ollama ne répondent pas.
- Conversation de 4 échanges, tous avec un identifiant de trace MLflow. La variable "MLFLOW_ENABLE_ASYNC_TRACE_LOGGING" fixée dans "start_tracing" suffit, pas besoin de la fixer avant l'import de mlflow.
- Latence : environ 25 s avec un outil, 8 s sans. Un tour avec outil fait deux appels au modèle, un pour choisir l'outil, un pour rédiger. Les tokens en entrée grossissent à chaque tour, de 2 823 à 7 211, parce que tout l'historique est renvoyé au modèle.
- Choix des outils cohérent et mémoire efficace : "fruits" puis "oui" sont compris dans leur contexte.
- Règles non respectées : un conseil sans appel à "rag_search_docs", une source non citée après "rag_search_docs", une confiserie notée D présentée comme un fruit, et des fibres annoncées à 0 g alors que la fiche dit "non renseigné". Sur 4 échanges, c'est une observation, pas une mesure. Cela rejoint les hypothèses de la section 5.4 du notebook.

### Phrases pour l'oral

- "search_product est dans un module commun parce que l'assistant et l'API s'en servent. Une seule fonction, une seule réponse pour un même produit."
- "Les outils reçoivent le parquet et les index par make_tools. Le modèle ne choisit que ses propres arguments, il ne peut pas changer la base interrogée."
- "Un tour avec outil coûte deux appels au modèle, c'est ce qui explique la latence de 25 secondes, et l'historique renvoyé à chaque tour fait grossir les tokens."

### Recherche par nom et index B-tree (09/12)

- Constat : "search_product" lit le Parquet, alors que la piste du 02/12 veut une API qui ne lit que PostgreSQL et Chroma. La décision du TP 22 dit encore l'inverse, à trancher avant de modifier le code.
- Par code, PostgreSQL trouve la ligne grâce à l'index B-tree de la clé primaire. DuckDB parcourt le fichier faute d'index.
- Par nom, "LIKE '%comté%'" ne peut pas utiliser un index B-tree, trié par le début du texte. "LIKE 'comté%'" le pourrait, mais raterait "AOP comté". Il faut donc chercher partout dans le nom, et les deux moteurs lisent toutes les lignes.
- Phrase pour l'oral : "Un index B-tree est trié par le début du texte. Il sert pour une recherche par code ou par début de nom, pas pour un nom cherché au milieu, comme comté dans AOP comté. Pour la recherche par nom, PostgreSQL et DuckDB lisent tout, l'avantage de PostgreSQL est la recherche par code."
- Si la recherche par nom est trop lente : une colonne "search_name", le nom sans majuscules ni accents calculé au chargement, avec un index trigramme "pg_trgm" dessus. Tâche ajoutée à "docs/todo.md", à mesurer avant de décider.
- Phrase pour l'oral : "Un index trigramme découpe les noms en morceaux de 3 lettres. Il retrouve un mot même au milieu du nom, ce qu'un B-tree ne sait pas faire. Je ne l'ajouterai que si la mesure montre que la recherche est trop lente."

### search_product lit PostgreSQL (09/12)

- "search_product" reçoit une connexion psycopg au lieu du parquet. Jointure "products" et "nutrients", "unaccent" pour ignorer les accents. L'extension est ajoutée en tête de "sql/create_db.sql", et "IF NOT EXISTS" permet de l'installer sur la base existante sans la vider.
- La connexion est ouverte une seule fois dans "main" de "agent.py", puis passée à "make_tools".
- Phrase pour l'oral : "Le nom tapé par l'utilisateur n'entre jamais dans le texte SQL. Il passe en paramètre, psycopg l'envoie à part, et PostgreSQL le traite comme une donnée. Les f-strings de la requête ne contiennent que des morceaux écrits dans mon code."
- Tests : la fixture "products_conn" de "tests/conftest.py" recrée le schéma de la base de test et insère 3 produits avant chaque test. 369 tests passent.
- Phrase pour l'oral : "Chaque test repart d'un schéma neuf avec les mêmes produits. Le résultat ne dépend ni de l'ordre des tests ni de ce qu'un autre test a écrit dans la base."
- Installer l'extension sur une base existante, sans la vider, conteneur "postgres" démarré : docker exec -it postgres psql -U postgres -d nutriscope -c "CREATE EXTENSION IF NOT EXISTS unaccent;". Remplacer "postgres" et "nutriscope" si "db.env" définit un autre "POSTGRES_USER" ou "POSTGRES_DB".

### Où stocker le modèle retenu, registry MLflow et GitLab (16/12)

- Constat : un formateur déconseille les fichiers de plus de 2 Mo dans Git. Le modèle retenu, le HistGradientBoosting réglé, pèse 27 Mo d'après l'ADR-001, et chaque réentraînement ajouterait 27 Mo à l'historique. L'ADR-001 dit encore "versionné dans Git", il faut le réviser.
- Options étudiées : garder le fichier joblib, Git LFS, régénérer le modèle au déploiement, un modèle plus léger, le registry MLflow. Le HistGradientBoosting par défaut passe sous 2 Mo, mais il perd environ 0,03 de score en validation croisée.
- Avec le registry MLflow : l'API charge "models:/nutriscore@champion" au lieu d'un chemin fixe. Elle dépend alors du serveur MLflow, qui doit être prêt au démarrage, avec un "healthcheck" dans docker-compose. Le serveur a besoin d'un "--default-artifact-root" sur un volume persistant, et le premier déploiement demande un entraînement avant que l'API puisse démarrer.
- Conséquences dans le code : le "unlink" de "mlflow.db" dans "scripts/log_models_mlflow.py" vide le registre à chaque entraînement, il faudra l'enlever. "mlflow.db" ne pourra plus être commitée. Les tests de l'API utiliseront un petit modèle factice, car la CI n'a pas de serveur MLflow.
- Piste GitLab : son Model registry accepte le client MLflow, donc le code change peu. Les commits, branches et tags se conservent avec l'import GitLab ou avec "git push --all" puis "--tags". Les artefacts MLflow actuels ne se migrent pas, et il n'existe pas encore de CI à convertir. À vérifier dans la documentation GitLab : l'offre qui inclut le registry, et la compatibilité des traces LangChain.
- Pas encore tranché : registry MLflow ou GitLab, Git LFS en solution plus simple. À décider avant d'écrire l'API et la CI, puis à reporter dans l'ADR-001 ou dans un nouvel ADR.
- Phrase pour l'oral : "Le modèle pèse 27 Mo et chaque version resterait dans l'historique Git. Un registry sépare le modèle du code et garde ses versions, mais l'API dépend alors d'un serveur de plus. J'ai pesé les deux avant de choisir."

### À faire

- Décider du stockage du modèle, puis réviser l'ADR-001.
- Si registry : enlever le "unlink" du script, ajouter le "healthcheck" et le volume des artefacts dans docker-compose.
- Mesurer l'historique avec "git count-objects -vH" avant une éventuelle migration vers GitLab.

# 17/12/2026 - TP 16, reprise du pipeline avant le notebook

### Fait

- "labels_tags" ajouté dans "SELECT_SQL" et "COLUMNS" de "src/extract.py", dans "COLUMN_SPECS" de "src/storage/convert_parquet.py" et dans "src/schema.py". La base PostgreSQL n'a pas cette colonne, seuls les parquets l'ont.
- Les boissons alcoolisées sont exclues dans "convert_parquet.py" avec un filtre sur "ALCOHOL_GROUP". La condition utilise "IS DISTINCT FROM", pour qu'un produit sans rayon ne soit pas écarté par erreur. Un NULL comparé avec "<>" donne NULL et la ligne disparaîtrait.
- Conséquence non prévue : l'étape parquet compare le Parquet à la base, et les deux n'avaient plus le même nombre de lignes. La vue "produits" de PostgreSQL dans "src/storage/run_queries.py" exclut donc aussi l'alcool. La base garde ces produits, seule la comparaison les ignore.
- "data/raw/sample_raw.parquet" régénéré avec "python -m scripts.make_sample_raw", sinon la source aplatie n'avait pas "labels_tags" et les tests échouaient.
- Tests : "labels_tags" ajouté aux produits de test, trois nouveaux tests, un sur l'alcool dans "test_convert_parquet.py", un sur "labels_tags" gardé en liste, un sur la comparaison base et Parquet avec un produit alcoolisé dans "test_run_queries.py". 364 tests passent, hors les 4 fichiers qui demandent langchain et llama_index.

### Chiffres du pipeline du 17/12

- Base : 525 308 produits, dont 4 833 en alcool. Parquet : 520 475 produits, plus aucun dossier "aisle=en-alcoholic-beverages". Base et Parquet donnent les mêmes contrôles.
- Dans le Parquet : 77 982 produits bio, 297 488 avec au moins un label, 102 105 avec "labels_tags" vide au sens NULL.
- Export des features : 459 506 lignes, SHA-256 1913a1d8da2ed11d1a4dc525eb6ca9cc5205eefd65faded799ec3674a72cc13e. Le split et l'empreinte diffèrent de ceux du 13/11, le modèle du TP 14 et 15 est à réentraîner avant de comparer des scores.

### À vérifier

- Les 102 105 NULL de "labels_tags" sont à traiter comme "pas de label" dans le notebook, sinon "bio" vaudra NULL au lieu de faux.
- Le journal du 07/12 annonçait environ 145 000 produits bio. Le chiffre de 77 982 vient du parquet de 520 475 produits, la différence est à expliquer avant de la citer à l'oral.
