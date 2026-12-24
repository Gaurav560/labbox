-- Chapter 15: who holds the connections? Run it from this folder with:  psql -f limits.sql
SELECT usename, application_name, state, count(*)
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY 1, 2, 3
ORDER BY 4 DESC;

-- TODO (task conn_limit): the report tool, which signs in as reports, may never again hold more than 5 connections; and
--   the ones it holds now are ended, so that their places are free today.
