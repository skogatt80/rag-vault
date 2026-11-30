---
zone: perso
type: note
---
Configuration du premier index, avant le passage à Postgres : client Chroma persistant sur disque, une collection `vault` avec la distance cosinus (`metadata={"hnsw:space": "cosine"}`), télémétrie coupée avec `Settings(anonymized_telemetry=False)`.

Le dossier de l'index est ignoré par git, car il contient le texte des notes.
