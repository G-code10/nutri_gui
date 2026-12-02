# Guide de contribution

Projet mené au début en groupe, christian-jeremy-guillaume puis seul par Guillaume, dans le cadre de la formation Développeur IA.

## 1. Branches

- "main" contient le code stable : les tests passent.
- Chaque sujet a sa propre branche, créée à partir de "main" :
  - "feat/..." pour une nouvelle fonctionnalité, par exemple "feat/api".
  - "refactor/..." pour un rangement ou une simplification sans changement de fonctionnalité, par exemple "refactor/storage".
  - "tp/..." pour le travail d'un TP, par exemple "tp/21-langchain".
- Une branche terminée est fusionnée dans "main". Les autres branches en cours récupèrent ensuite "main".

## 2. Commits

- Un commit par étape terminée, seulement quand les tests passent.
- Un commit ne mélange pas deux sujets.
- Message court en français, qui dit ce que fait le changement, par exemple "Déplace la connexion PostgreSQL dans storage/db_connection".

## 3. Avant chaque commit

- Lancer "python -m pytest tests", avec la base de test démarrée.
- Après un déplacement ou un renommage, chercher l'ancien nom dans tout le dépôt : il ne doit plus apparaître.
- Mettre à jour la documentation qui cite les fichiers modifiés.

## 4. Ce qui est versionné

- Versionnés : le code ("src/", "nutriscope/", "scripts/", "sql/"), les tests, la documentation de "docs/", y compris les rapports générés dans "docs/data/".
- Non versionnés : les données ("data/"), les environnements virtuels, "db.env" qui contient le mot de passe de la base, et les caches.
- Les notebooks de "notebooks/" sont des brouillons. Ils sont versionnés pendant la formation et seront retirés du dépôt final.

## 5. Suivi

- Les décisions, problèmes rencontrés et avancées sont notés dans "docs/journal.md".
