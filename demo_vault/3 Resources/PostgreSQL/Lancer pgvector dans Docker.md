---
zone: perso
type: note
---
L'image `pgvector/pgvector` (par exemple `pgvector/pgvector:pg17`) fournit PostgreSQL avec l'extension déjà compilée ; il reste à exécuter `CREATE EXTENSION vector;` dans la base.

Je lance le conteneur avec un volume nommé pour les données et le port publié sur 127.0.0.1 seulement. Le mot de passe est passé par variable d'environnement depuis un fichier `.env` ignoré par git, jamais écrit dans le code.
