---
zone: perso
type: note
---
Ollama s'installe avec l'installeur Windows officiel et tourne ensuite en tâche de fond. Son API écoute sur http://localhost:11434. Pour récupérer un modèle : `ollama pull qwen3:8b` ; `ollama list` affiche les modèles téléchargés et `ollama ps` ceux qui sont chargés en mémoire.

Les modèles sont rangés dans `~/.ollama/models`. La variable d'environnement `OLLAMA_MODELS` permet de les mettre sur un autre disque, à condition de redémarrer Ollama ensuite.
