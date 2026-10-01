# rag-vault

RAG local sur le vault Obsidian (`C:\Users\mathy\SecondBrain`) : LlamaIndex + Chroma + Ollama, sans aucun appel cloud.

## Usage

```powershell
uv sync
uv run python rag.py index --embed bge-m3            # (re)construit chroma_vault/bge-m3/
uv run python rag.py ask "ta question" --embed bge-m3
uv run python eval/evaluate.py --embed bge-m3 qwen3-embedding:0.6b
```

Prérequis : Ollama sur `http://localhost:11434` avec `bge-m3`, `qwen3-embedding:0.6b` et `qwen3:8b`.

## Confidentialité

Par défaut (index public, celui de `server.py` et de `eval/evaluate.py`) :

- `5 Local/`, `graphify-out/`, `copilot/` (à la racine) et tous les dossiers cachés (`.obsidian`, `.smart-env`, `.git`…) sont élagués **par chemin** : jamais ouverts.
- Les notes dont le frontmatter porte `zone: local` sont exclues à la lecture.
- `chroma_vault/`, `chroma_vault_local/` et `eval/results/` contiennent du texte du vault : ignorés par git.
- Télémétrie Chroma désactivée.

### Index privé (`--include-local`, pour Jarvis)

```powershell
uv run --env-file .env python rag.py index --backend pg --include-local
```

- Indexe aussi `5 Local/` et les notes `zone: local`, pour un usage 100 % local (Jarvis).
- Stockage séparé : schéma Postgres `private` (table `private.data_vault_bge_m3`), sur lequel le rôle `claude_ro` du MCP Postgres n'a aucun droit ; dossier `chroma_vault_local/` pour Chroma. Aucun nom de modèle ne mène à ce stockage : seul le drapeau le sélectionne.
- `ask --include-local` refuse de s'exécuter hors d'un vrai terminal (sortie redirigée, donc lue par un agent).
- **À lancer par Mathys seulement, jamais par un agent IA** : la sortie partirait dans le contexte d'un LLM cloud. Ne jamais accorder de droit sur le schéma `private` à `claude_ro`.

## Évaluation (hit@5)

30 questions dans `eval/questions.csv`, chacune avec la note attendue. Une question réussit si la note attendue figure parmi les 5 notes distinctes les mieux classées.
Index du 2026-09-29 : 105 notes, 403 chunks (`SentenceSplitter` 512/64), distance cosinus.

| Embedding | hit@5 | Échecs | Indexation |
|---|---|---|---|
| **`bge-m3`** (retenu) | **28/30 = 93,3 %** | Smart Connections (P3-01), upsert PostgreSQL | 24 s |
| `qwen3-embedding:0.6b` | 26/30 = 86,7 % | P3-01, P5-11, P5-05, Abonnements et limites | 61 s |

Sources `zone: local` renvoyées pendant les 60 recherches : **0**.

Hors ligne (2026-09-29, Wi-Fi coupé, `pypi.org` non résolu) : `ask` répond et `bge-m3` refait 28/30. Nécessite un premier lancement connecté pour remplir les caches tiktoken/nltk.

`qwen3-embedding` est utilisé sans instruction de requête : un préfixe d'instruction pourrait l'améliorer.

## Postgres + pgvector, recherche hybride et reranking

```powershell
# .env (ignoré par git) : PG_RAG_PASSWORD=<mot de passe généré localement>
$env:POSTGRES_PASSWORD = ((Get-Content .env -Raw) -split '=',2)[1]
docker run -d --name pg-rag -e POSTGRES_PASSWORD -e POSTGRES_DB=ragdb -p 127.0.0.1:5432:5432 -v pg-rag-data:/var/lib/postgresql pgvector/pgvector:pg18
Remove-Item Env:POSTGRES_PASSWORD
uv run --env-file .env python rag.py index --embed bge-m3 --backend pg
uv run --env-file .env python rag.py ask "ta question" --backend pg --rerank
uv run --env-file .env python eval/evaluate.py --embed bge-m3 --backend pg --rerank
```

- PostgreSQL 18.6, pgvector 0.8.6, port publié sur `127.0.0.1` seulement.
- `PGVectorStore` : `embed_dim=1024`, `hybrid_search=True`, `text_search_config="french"` (colonne `tsvector` en français), distance cosinus, recherche exacte (pas d'index HNSW à cette taille).
- Requête : `vector_store_query_mode="hybrid"`, 20 chunks denses + 20 chunks plein texte.
- Reranker `BAAI/bge-reranker-v2-m3` via `SentenceTransformerRerank(device="cpu")` : le GPU reste au LLM. (`FlagEmbeddingReranker` n'expose pas de `device`.)

Index du 2026-09-29 : 105 notes, 406 chunks, même corpus pour les trois lignes.

| Configuration (`bge-m3`) | hit@5 | Échecs | Latence / question |
|---|---|---|---|
| Chroma, dense (P7-01) | 28/30 = 93,3 % | P3-01, upsert PostgreSQL | — |
| pgvector hybride, sans reranker | 28/30 = 93,3 % | P3-01, upsert PostgreSQL | ≈ 2,2 s |
| **pgvector hybride + reranker CPU** | **30/30 = 100 %** | — | ≈ 19 s (+ 69 s de chargement unique) |

**Écart : +2 questions (+6,7 points) grâce au reranker.** Sans lui, l'hybride n'apporte rien : `PGVectorStore` concatène les résultats denses puis lexicaux sans les fusionner, donc le top 5 reste celui de la recherche dense. Le reranker est ce qui remet les deux listes sur une même échelle. Coût : ≈ 9× la latence de recherche sur CPU.

Sources `zone: local` renvoyées : **0** dans chaque configuration.
