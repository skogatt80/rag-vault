---
zone: perso
type: note
---
Sans index, pgvector compare la requête à tous les vecteurs : le résultat est exact, et sur quelques milliers de lignes cela reste rapide. Un index HNSW donne une recherche approximative bien plus rapide sur des centaines de milliers de vecteurs, au prix d'une construction lente et gourmande en mémoire, et d'un rappel légèrement inférieur.

L'index IVFFlat se construit plus vite mais doit être créé après le chargement des données. Pour quelques centaines de notes, la recherche exacte suffit.
