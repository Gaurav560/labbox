-- Chapter 15: who holds the connections? Run it from this folder with:  psql -f limits.sql
SELECT usename, application_name, state, count(*)
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY 1, 2, 3
ORDER BY 4 DESC;

-- TODO (task conn_limit): the report tool may never again hold more than 5 connections: give the reports role a
--   connection limit of 5, then end its sessions (the tool reconnects with at most 5).
