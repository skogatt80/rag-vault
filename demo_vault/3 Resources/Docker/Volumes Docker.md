---
zone: perso
type: note
---
Un conteneur est jetable : ce qu'il écrit dans son propre système de fichiers disparaît avec lui. Un volume nommé (`-v pg-data:/var/lib/postgresql/data`) garde les données d'une base même si le conteneur est supprimé puis recréé.

`docker volume ls` liste les volumes ; `docker volume rm` les supprime pour de bon. Un montage de dossier (bind mount) relie à la place un dossier de la machine.
