---
zone: perso
type: note
---
Sur une carte de 8 Go, la mémoire part vite dans le cache K/V du contexte. `OLLAMA_FLASH_ATTENTION=1` active l'attention optimisée, et `OLLAMA_KV_CACHE_TYPE=q8_0` stocke alors le cache sur 8 bits au lieu de 16 : il occupe environ moitié moins de place, pour une perte de qualité en général négligeable. Si un modèle se met à répondre n'importe quoi, revenir à `f16`.

`OLLAMA_KEEP_ALIVE` fixe combien de temps un modèle reste chargé après la dernière requête (5 minutes par défaut).
