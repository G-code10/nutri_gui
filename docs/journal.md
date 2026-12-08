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

### Journalisation (07/12 et 08/12)

- Journal JSONL dans "data/assistant_log.jsonl" : une ligne par échange avec la question, les outils appelés et leurs arguments, la latence, les tokens, la réponse et l'identifiant de la trace MLflow. Premier essai : 22,8 s et 3 301 tokens en entrée pour une question avec un outil.
- Traces MLflow avec "mlflow.langchain.autolog()", écriture forcée tout de suite.
- Décision du 08/12 : les traces vont au serveur MLflow du docker-compose, donc dans la même base que les modèles, "mlflow/mlflow.db", dans l'expérience "nutriscope-assistant". Un serveur MLflow ne lit qu'une base, une base séparée demandait un second service dans le docker-compose, jugé trop complexe.
- Contrepartie : cette base est commitée et les traces contiennent les conversations entières. Surveiller sa taille et supprimer les traces de test depuis l'interface, jamais le fichier, qui garde aussi les runs des modèles cités par l'ADR-001.
- Phrase pour l'oral : "Chaque échange laisse une ligne JSONL facile à compter, et une trace MLflow détaillée étape par étape. Les deux sont reliées par l'identifiant de la trace."
