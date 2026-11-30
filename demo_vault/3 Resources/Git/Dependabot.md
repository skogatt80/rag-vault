---
zone: perso
type: note
---
Dependabot surveille les dépendances et ouvre des pull requests de mise à jour. Configuration dans `.github/dependabot.yml` : un bloc par écosystème (paquets Python, actions GitHub), avec une fréquence (`weekly`).

Chaque PR passe par la CI comme les autres ; je les fusionne si les tests passent, après un coup d'œil aux notes de version pour les versions majeures.
