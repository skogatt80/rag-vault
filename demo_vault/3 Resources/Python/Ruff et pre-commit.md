---
zone: perso
type: note
---
Ruff remplace flake8, isort et black : `ruff check` pour le lint (`--fix` pour corriger), `ruff format` pour la mise en forme.

pre-commit exécute ces vérifications avant chaque commit : on décrit les hooks dans `.pre-commit-config.yaml`, puis `pre-commit install` les branche sur le dépôt. `pre-commit run --all-files` vérifie tout le projet d'un coup.
