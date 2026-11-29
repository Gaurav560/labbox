-- Chapter 15: who holds the connections? Run it from this folder with:  psql -f limits.sql
SELECT usename, application_name, state, count(*)
FROM pg_stat_activity
WHERE backend_type = 'client backend'
GROUP BY 1, 2, 3
ORDER BY 4 DESC;

-- The report tool may never again hold more than 5 connections; then end the 70 it holds now.
ALTER ROLE reports CONNECTION LIMIT 5;
SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity WHERE usename = 'reports';
