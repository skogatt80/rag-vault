---
zone: perso
type: note
---
PostgreSQL découpe un texte en lexèmes avec `to_tsvector('french', texte)` et la requête avec `plainto_tsquery('french', ...)`. La configuration `french` réduit les mots à leur racine : « note » et « notes », ou « indexer » et « indexé », tombent sur le même lexème.

Les accents ne sont pas retirés par défaut : il faut l'extension `unaccent`. Un index GIN sur la colonne `tsvector` accélère la recherche.
