---
zone: perso
type: note
---
pytest découvre les fichiers `test_*.py` et les fonctions `test_*`. Fixtures utiles : `tmp_path`, un dossier temporaire propre à chaque test, et `monkeypatch`, qui remplace un attribut ou une variable d'environnement (`monkeypatch.setenv`, `monkeypatch.delenv`) et restaure tout à la fin du test.

`@pytest.mark.parametrize` rejoue un test sur plusieurs jeux d'entrées.
