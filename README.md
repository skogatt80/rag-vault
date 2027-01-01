# rag-vault

[![ci](https://github.com/skogatt80/rag-vault/actions/workflows/ci.yml/badge.svg)](https://github.com/skogatt80/rag-vault/actions/workflows/ci.yml)
[![licence: MIT](https://img.shields.io/badge/licence-MIT-blue)](LICENSE)

**EN.** Fully local RAG over an Obsidian vault: LlamaIndex, Ollama embeddings (bge-m3), Chroma or
PostgreSQL/pgvector with hybrid dense + French full-text search, and an optional CPU cross-encoder
reranker. No cloud call. Private notes (a private folder and notes tagged `zone: local`) never reach
the shared index, and a leak check runs with every evaluation. Retrieval is measured with hit@5,
hit@1 and MRR on a fixed question set: 30/30 on my real vault with the reranker (private, so not
reproducible), and a public demo corpus lets anyone rerun the evaluation. A small comparison of three
local LLMs is included. It also serves vault search to Claude Code through
an MCP server, and feeds the local voice assistant [jarvis](https://github.com/skogatt80/jarvis).

---

## Problème

Poser des questions en français à ses propres notes, sans les envoyer à un service en ligne, sans
laisser les notes privées entrer dans un index partagé, et en mesurant si la bonne note est retrouvée.

## Architecture

RAG 100 % local sur un vault Obsidian : LlamaIndex, embeddings Ollama, Chroma ou PostgreSQL/pgvector,
reranker optionnel sur CPU, LLM `qwen3:8b`. Aucun appel cloud. Exception à connaître : le serveur MCP
remet des extraits de l'index partagé à l'agent qui l'appelle, et le LLM de cet agent peut être en ligne.

```
notes .md ─▶ filtre confidentialité ─▶ chunks 512/64 ─▶ bge-m3 (Ollama) ─▶ Chroma │ pgvector
                                                                                 │
question ─▶ recherche dense (+ plein texte français sur pgvector) ─▶ reranker CPU ─▶ qwen3:8b ─▶ réponse + sources
```

## Démarrage rapide (corpus de démo)

Prérequis : [uv](https://docs.astral.sh/uv/) et [Ollama](https://ollama.com) avec `bge-m3` et `qwen3:8b`.

```powershell
uv sync
uv run python rag.py index --corpus demo                       # indexe demo_vault/ dans chroma_demo/
uv run python rag.py ask "Comment exposer un port Docker en local ?" --corpus demo
uv run python eval/evaluate.py --corpus demo --embed bge-m3 qwen3-embedding:0.6b
```

`demo_vault/` contient 28 notes publiques rangées en PARA et 3 notes privées fictives, plus
`eval/demo_questions.csv` (une question par note publique, formulée autrement que la note). Le corpus
de démo a son propre stockage (dossier `chroma_demo/`, table Postgres `demo_*`) : il ne touche jamais
l'index du vrai vault.

Pour son propre vault : `RAG_VAULT_DIR` (par défaut `~/SecondBrain`), puis les mêmes commandes sans
`--corpus demo`.

Ollama est cherché sur `http://127.0.0.1:11434` ; `RAG_OLLAMA_URL` change cette adresse. Vers une autre
machine, le texte des notes sort du PC. Éviter `localhost` sous Windows : l'IPv6 y est essayé d'abord, et
chaque nouvelle connexion attend environ 2 s (embedding d'une question avec un client neuf : 2,63 s avec
`localhost`, 0,43 s avec `127.0.0.1`, médianes de 3 et 5 essais).

## Confidentialité

Index partagé (celui du serveur MCP et de l'évaluation) :

- Le dossier privé `5 Local/`, `graphify-out/`, `copilot/` (à la racine) et tous les dossiers cachés
  (`.obsidian`, `.git`…) sont élagués **par chemin** : jamais ouverts.
- Les notes dont le frontmatter porte `zone: local` sont exclues à la lecture.
- Le serveur MCP filtre encore le dossier privé à la sortie, au cas où un index serait périmé.
- Index, résultats d'évaluation et questions du vrai vault contiennent du texte des notes : ignorés
  par git. Télémétrie Chroma désactivée.

Index privé (`--include-local`, pour l'assistant vocal, 100 % local) :

- Stockage séparé : dossier `chroma_vault_local/`, ou schéma Postgres `private`, sur lequel le rôle
  en lecture seule du serveur MCP n'a aucun droit. Aucun nom de modèle ne mène à ce stockage : seul
  le drapeau le sélectionne, et il est refusé pour le corpus de démo.
- `ask --include-local` refuse de s'exécuter hors d'un vrai terminal (sortie redirigée, donc
  potentiellement lue par un agent IA dont le LLM tourne dans le cloud).

## Évaluation de la recherche

Une question réussit si la note attendue figure parmi les 5 notes distinctes les mieux classées
(hit@5) ; hit@1 et MRR mesurent en plus son rang. Chaque évaluation compte aussi les sources privées
renvoyées.

**Corpus de démo** (public, reproductible : 28 notes, 28 questions, 2026-11-30 ; les trois premières lignes
refaites à l'identique le 2026-12-31) :

| Configuration | hit@5 | hit@1 | MRR | Sources privées |
|---|---|---|---|---|
| Chroma, `bge-m3` | 28/28 | 26/28 | 0,955 | 0 |
| Chroma, `qwen3-embedding:0.6b` | 28/28 | 26/28 | 0,958 | 0 |
| pgvector hybride, `bge-m3` | 28/28 | 26/28 | 0,955 | 0 |
| pgvector hybride + reranker CPU | 27/28 | 25/28 | 0,929 | 0 |

Avec 28 notes, le hit@5 sature : c'est le rang (hit@1, MRR) qui départage. Ici, le reranker fait
moins bien que la recherche dense : il rate la question sur la télémétrie, posée avec les mots
« statistiques d'usage », et place devant une note de projet qui parle de ne rien envoyer en ligne.
Sur le vrai vault, plus gros et plus ambigu, il apporte au contraire 2 questions de plus (ci-dessous) :
un réglage se valide sur le corpus visé, pas sur une démo.

**Vault réel** (privé : 105 notes, 406 chunks, 30 questions, 2026-09-29) :

| Configuration (`bge-m3`) | hit@5 | Latence / question |
|---|---|---|
| Chroma, dense | 28/30 = 93,3 % | — |
| pgvector hybride, sans reranker | 28/30 = 93,3 % | ≈ 2,2 s |
| **pgvector hybride + reranker CPU** | **30/30 = 100 %** | ≈ 19 s (+ 69 s de chargement unique) |

`qwen3-embedding:0.6b` (Chroma, sans instruction de requête) : 26/30 = 86,7 %, indexation 61 s contre
24 s pour `bge-m3`. Sources privées renvoyées : 0 dans chaque configuration. Hors ligne (Wi-Fi coupé),
`ask` répond et `bge-m3` refait 28/30.

**Ce que ça montre.** Sans reranker, l'hybride n'apporte rien : `PGVectorStore` concatène les résultats
denses puis lexicaux sans les fusionner, donc le top 5 reste celui de la recherche dense. Le reranker
remet les deux listes sur une même échelle (+2 questions sur 30), pour ≈ 9 fois la latence sur CPU.

## Comparaison de LLM locaux

18 questions sur le corpus de démo (dont 2 sans réponse dans les notes), mêmes 5 passages et même prompt
pour chaque modèle, température 0, réflexion désactivée, RTX 4070 Laptop 8 Go, 2026-12-31 :

| Mesure | `qwen3:8b` | `qwen3.5:9b` | `qwen3.5:4b` |
|---|---|---|---|
| Exactitude | 17,5/18 | 18/18 | 16,5/18 |
| Réponses fidèles aux passages | 18/18 | 18/18 | 11/18 |
| Réponse complète, médiane | 1,7 s | 2,5 s | 1,7 s |
| Débit, médiane (tokens/s) | 35,8 | 33,6 | 57,0 |

`qwen3:8b` et `qwen3.5:9b` sont à égalité ; `qwen3:8b` reste le modèle par défaut. **Limites :** peu de
questions, et faciles ; un seul passage ; un seul correcteur, lui-même un LLM. Un écart d'un point ne
prouve rien. Protocole et tableau complet : [eval/llm_comparison.md](eval/llm_comparison.md).

```powershell
uv run python eval/compare_llms.py qwen3:8b qwen3.5:9b qwen3.5:4b   # réponses dans eval/results/, à noter à la main
```

## Postgres + pgvector

```powershell
# .env (ignoré par git) : PG_RAG_PASSWORD=<mot de passe généré localement>
$env:POSTGRES_PASSWORD = ((Get-Content .env -Raw) -split '=',2)[1]
docker run -d --name pg-rag -e POSTGRES_PASSWORD -e POSTGRES_DB=ragdb -p 127.0.0.1:5432:5432 -v pg-rag-data:/var/lib/postgresql pgvector/pgvector:0.8.7-pg18
Remove-Item Env:POSTGRES_PASSWORD
uv run --env-file .env python rag.py index --backend pg
uv run --env-file .env python rag.py ask "ta question" --backend pg --rerank
uv run --env-file .env python eval/evaluate.py --backend pg --rerank
```

- Port publié sur `127.0.0.1` seulement ; mot de passe lu dans l'environnement, jamais dans le code.
- `PGVectorStore` : `embed_dim=1024`, `hybrid_search=True`, `text_search_config="french"`, distance
  cosinus, recherche exacte (pas d'index HNSW à cette taille).
- Requête : `vector_store_query_mode="hybrid"`, 20 chunks denses + 20 chunks plein texte.
- Reranker `BAAI/bge-reranker-v2-m3` via `SentenceTransformerRerank(device="cpu")` : le GPU reste au LLM.

## Serveur MCP (Claude Code)

`server.py` expose un outil `search_notes` (extraits seulement, sans LLM) sur l'index partagé :
`uv run --env-file .env server.py`. Variables : `VAULT_RAG_BACKEND` (`pg` par défaut) et
`VAULT_RAG_RERANK=1`.

## Développement

```powershell
uv run pytest -q
uv run ruff check . ; uv run ruff format --check .
```

Licence : [MIT](LICENSE).
