-- Chapter 12: who waits, and for whom? Run it from this folder with:  psql -f blockers.sql
SELECT pid, application_name, state, wait_event_type, wait_event,
       pg_blocking_pids(pid)  AS blocked_by,
       now() - xact_start     AS in_transaction_for,
       left(query, 45)        AS query
FROM pg_stat_activity
WHERE datname = 'gridpay' AND pid <> pg_backend_pid() AND application_name <> ''
ORDER BY xact_start;

-- TODO (task kill_blocker): follow blocked_by to the session at the root of the chain, the one that blocks others and
--   waits for nobody. It is idle in transaction: there is no query to cancel. End its session.
