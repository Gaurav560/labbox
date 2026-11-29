-- Chapter 4: what has been changed on this server, and where? Run it from this folder with:  psql -f settings.sql
SELECT name, setting, unit, source
FROM pg_settings
WHERE source NOT IN ('default', 'client', 'session', 'override')
ORDER BY source, name;
