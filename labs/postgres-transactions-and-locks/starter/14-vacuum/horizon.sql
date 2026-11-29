-- Chapter 14: who is holding the cleaner back? Run it from this folder with:  psql -f horizon.sql
-- backend_xmin: the oldest transaction a session's snapshot still needs. VACUUM cannot remove any row version that the
-- oldest of these might still see.
SELECT pid, application_name, state, backend_xmin, age(backend_xmin) AS xmin_age, now() - xact_start AS open_for
FROM pg_stat_activity
WHERE backend_xmin IS NOT NULL
ORDER BY age(backend_xmin) DESC;

-- TODO (task vacuum_blocker): end the session with the oldest snapshot (it has been idle in transaction for hours),
--   then VACUUM (VERBOSE) wallets, and read how many dead row versions it removed.
