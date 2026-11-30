---
zone: perso
type: note
---
Un modèle quantifié stocke ses poids sur moins de bits. Ordre de grandeur de la mémoire : nombre de paramètres × bits par poids / 8, plus le contexte. Un modèle de 8 milliards de paramètres en Q4_K_M (environ 4,8 bits par poids) pèse autour de 5 Go ; en Q8_0, près de 8,5 Go.

Q4_K_M est le compromis habituel ; descendre en Q3 ou Q2 dégrade nettement les réponses.
