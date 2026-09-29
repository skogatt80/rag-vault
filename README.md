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

- `5 Local/`, `graphify-out/`, `copilot/` (à la racine) et tous les dossiers cachés (`.obsidian`, `.smart-env`, `.git`…) sont élagués **par chemin** : jamais ouverts.
- Les notes dont le frontmatter porte `zone: local` sont exclues à la lecture.
- `chroma_vault/` et `eval/results/` contiennent du texte du vault : ignorés par git.
- Télémétrie Chroma désactivée.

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
