-- Chapter 1: who is connected to Gridpay right now, and what is each connection doing?
-- Run it from this folder with:  psql -f sessions.sql
SELECT pid,
       application_name,
       state,
       wait_event,
       CASE WHEN state = 'active' THEN now() - query_start END AS running_for,
       left(query, 40)     AS query
FROM pg_stat_activity
WHERE datname = 'gridpay' AND pid <> pg_backend_pid()
ORDER BY query_start;

-- The statement export had been running one query for many minutes: stop only that query.
SELECT pg_cancel_backend(pid)
FROM pg_stat_activity
WHERE application_name = 'statement-export' AND state = 'active';
