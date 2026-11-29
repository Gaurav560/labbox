-- Chapter 12: who waits, and for whom? Run it from this folder with:  psql -f blockers.sql
SELECT pid, application_name, state, wait_event_type, wait_event,
       pg_blocking_pids(pid)  AS blocked_by,
       now() - xact_start     AS in_transaction_for,
       left(query, 45)        AS query
FROM pg_stat_activity
WHERE datname = 'gridpay' AND pid <> pg_backend_pid() AND application_name <> ''
ORDER BY xact_start;

-- The root of the chain blocks others and waits for nobody: the forgotten analysis, idle in transaction. Cancelling
-- does nothing (it runs no query); ending its session rolls its transaction back and releases its lock.
SELECT pg_terminate_backend(pid) FROM pg_stat_activity
WHERE application_name = 'tariff-analysis' AND state = 'idle in transaction';
