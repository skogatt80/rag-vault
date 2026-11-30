---
zone: etudes
type: note
---
Un modèle d'embedding encode la question et le passage séparément, puis compare deux vecteurs. Un reranker (cross-encoder, par exemple `BAAI/bge-reranker-v2-m3`) lit la question et le passage ensemble et produit un score de pertinence : plus précis, mais un passage à la fois, donc coûteux.

On le réserve aux vingt à quarante candidats sortis de la première recherche. Sur CPU, compter plusieurs secondes par question.
