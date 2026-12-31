# Comparaison de LLM locaux (2026-12-31)

`uv run python eval/compare_llms.py qwen3:8b qwen3.5:9b qwen3.5:4b`

Protocole : 18 questions sur `demo_vault/` (16 du jeu de démonstration, 2 sans réponse dans les
notes), mêmes 5 passages retrouvés par bge-m3, même prompt, `num_ctx` 8192, température 0,
réflexion désactivée, un seul modèle chargé à la fois. RTX 4070 Laptop 8 Go, Ollama 0.40.26, Q4.

| Mesure | qwen3:8b | qwen3.5:9b | qwen3.5:4b |
|---|---|---|---|
| Exactitude (/18) | 17,5 | 18 | 16,5 |
| Réponses fidèles aux passages | 18/18 | 18/18 | 11/18 |
| Français sans défaut | 17/18 | 16/18 | 17/18 |
| Source citée | 16/16 | 15/16 | 7/16 |
| Appels d'outils corrects | 3/3 | 3/3 | 3/3 |
| Débit (tokens/s, médiane) | 35,8 | 33,6 | 57,0 |
| Premier token (s, médiane) | 0,39 | 0,49 | 0,38 |
| Réponse complète (s, médiane) | 1,7 | 2,5 | 1,7 |
| Taille chargée (Go) | 5,6 | 5,4 | 3,2 |
| Part sur GPU | 100 % | 100 % | 100 % |

Lecture : qwen3:8b et qwen3.5:9b sont à égalité sur ce jeu ; qwen3.5:4b ajoute ou déforme une
information dans 7 réponses sur 18. Le modèle par défaut reste qwen3:8b.

Limites : un seul passage, questions courtes et faciles, un seul correcteur (un LLM, sur une feuille
mélangée sans nom de modèle). Un écart d'un point n'est pas significatif. Une purge de cache disque
tournait pendant les mesures de vitesse.
