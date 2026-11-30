---
zone: etudes
type: note
---
La recherche sémantique retrouve les paraphrases ; la recherche lexicale (plein texte, BM25) retrouve les termes exacts : noms de commandes, sigles, numéros de version. Une recherche hybride lance les deux.

Les scores n'étant pas sur la même échelle, on fusionne par les rangs, par exemple avec la Reciprocal Rank Fusion (somme de 1/(60 + rang)), ou on confie les deux listes à un reranker.
