---
zone: perso
type: note
---
`-p 5432:5432` publie le port sur toutes les interfaces réseau : la base devient joignable depuis le Wi-Fi du café. Sous Linux, Docker écrit ses propres règles iptables et contourne un pare-feu comme ufw.

`-p 127.0.0.1:5432:5432` limite l'accès à la machine elle-même, ce qui suffit pour un usage local.
