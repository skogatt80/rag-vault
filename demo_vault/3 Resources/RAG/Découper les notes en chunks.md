---
zone: etudes
type: note
---
Avant l'indexation, chaque note est découpée en morceaux. J'ai retenu 512 tokens avec 64 tokens de chevauchement, coupés aux limites de phrases (`SentenceSplitter` de LlamaIndex).

Trop petits, les morceaux perdent le contexte ; trop grands, leur vecteur mélange plusieurs sujets et la recherche devient floue. Le chevauchement évite qu'une idée soit coupée en deux.
