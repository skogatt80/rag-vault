---
zone: perso
type: note
---
`uv init` crée le projet, `uv add paquet` ajoute une dépendance et met à jour `pyproject.toml` et `uv.lock`. `uv run` exécute une commande dans l'environnement du projet en le synchronisant au besoin.

En CI, `uv sync --locked` installe exactement les versions du verrou et échoue s'il n'est plus à jour. La version de Python est fixée dans `.python-version`. Jamais de `pip install` global.
