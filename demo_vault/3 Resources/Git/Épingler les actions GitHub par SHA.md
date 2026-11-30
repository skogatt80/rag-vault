---
zone: perso
type: note
---
Dans un workflow, `uses: actions/checkout@v4` suit un tag que son auteur peut déplacer : si le dépôt de l'action est compromis, le tag peut pointer vers du code malveillant.

Référencer le commit complet (`uses: actions/checkout@<sha de 40 caractères> # v4.2.2`) fige le code exécuté. Le commentaire garde la version lisible, et Dependabot sait mettre à jour le SHA.
