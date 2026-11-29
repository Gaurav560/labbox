-- Chapter 4: what has been changed on this server, and where? Run it from this folder with:  psql -f settings.sql

-- TODO (task setting_source): every setting that is not at its built-in default, leaving out what your own
--   connection set, with four columns: name, setting, unit, source  (pg_settings; sources to leave out: 'default',
--   'client', 'session', 'override'), ordered by source, then name.
