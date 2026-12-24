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

-- TODO (task find_sessions): one session has been running the same query for far too long. Find its pid in the result
--   above, then stop that query and only that query: the session itself must stay connected. You can write the command
--   here, or type it in psql.
