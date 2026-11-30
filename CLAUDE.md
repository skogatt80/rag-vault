# rag-vault

## Mission
RAG 100 % local sur un vault Obsidian (LlamaIndex, Ollama, Chroma ou pgvector, reranker CPU), serveur
MCP pour Claude Code, et index privé pour l'assistant vocal jarvis.

## Commandes
- Installation : `uv sync`
- Tests : `uv run pytest -q` ; lint : `uv run ruff check . ; uv run ruff format --check .`
- Démo (sans danger) : `uv run python rag.py index --corpus demo` puis
  `uv run python eval/evaluate.py --corpus demo`
- Postgres : préfixer par `uv run --env-file .env` (mot de passe `PG_RAG_PASSWORD`).

## Confidentialité (non négociable)
- Un agent n'utilise que le corpus `demo` ou l'index partagé. **Jamais** `--include-local`, ni lecture
  de `eval/questions.csv`, `eval/results/`, `chroma_vault*/` ou du schéma Postgres `private`.
- Ne jamais afficher le contenu de `.env`.
- Le dossier privé et les notes `zone: local` ne doivent jamais entrer dans l'index partagé : tout
  changement du filtrage passe par un test dans `tests/test_rag.py`.

## Après chaque modification de code
Lancer `uv run pytest -q` puis `uv run ruff check .` sans attendre qu'on le demande, et donner le
résultat réel.

## Conventions
- Dépendances via `uv add` (jamais `pip`) ; `uv.lock` versionné, la CI utilise `--locked`.
- jarvis importe `rag` et rien d'autre d'ici : garder son API (`load_index`, `query_engine`,
  `ollama_llm`, `DEFAULT_EMBED`) compatible.
- Une issue = une branche `feat/<issue>` = une PR. Actions GitHub épinglées par SHA.
