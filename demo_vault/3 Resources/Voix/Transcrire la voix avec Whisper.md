---
zone: perso
type: note
---
`faster-whisper` réimplémente Whisper avec CTranslate2 : plus rapide et moins gourmand que la version d'origine. Le modèle `large-v3-turbo` est un bon compromis vitesse/qualité en français.

Sur GPU, `compute_type="float16"` ; sur CPU, `int8`. Le filtre VAD (`vad_filter=True`) coupe les silences avant la transcription, ce qui évite des phrases inventées sur du bruit.
