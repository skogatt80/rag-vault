---
zone: etudes
type: note
---
`bge-m3` : multilingue, vecteurs de 1024 dimensions, textes jusqu'à 8192 tokens ; bon sur le français. `qwen3-embedding:0.6b` : léger et multilingue, prévu pour recevoir une instruction devant les requêtes (sans elle, il perd un peu). `nomic-embed-text` : 768 dimensions, entraîné surtout sur l'anglais.

Pour comparer, je mesure le hit@5 de chacun sur les mêmes questions plutôt que de me fier aux classements publics.
