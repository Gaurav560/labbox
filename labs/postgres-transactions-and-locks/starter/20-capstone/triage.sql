-- Chapter 20: the runbook's first questions, ready to run. From this folder:  psql -f triage.sql

\echo == Who is connected, and who waits for whom?
SELECT pid, application_name AS app, state, wait_event_type AS waits_for, pg_blocking_pids(pid) AS blocked_by,
       to_char(now() - xact_start, 'HH24:MI:SS') AS open_for, left(query, 34) AS query
FROM pg_stat_activity WHERE datname = 'gridpay' AND pid <> pg_backend_pid() ORDER BY xact_start;

\echo == Which statements use the time?
SELECT calls, round(total_exec_time) AS total_ms, round(mean_exec_time::numeric, 2) AS mean_ms, left(query, 61) AS query
FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 3;

\echo == Is the server out of connections? Is cleanup held back?
SELECT count(*) AS connections, current_setting('max_connections') AS allowed,
       max(age(backend_xmin)) AS oldest_xmin_age, max(now() - xact_start) AS oldest_transaction
FROM pg_stat_activity;
