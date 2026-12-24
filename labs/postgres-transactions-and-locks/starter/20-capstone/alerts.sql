-- Chapter 20: numbers that should ring before the consumers do. From this folder:  psql -f alerts.sql
-- To try it out, lower the limit for an open transaction (in seconds):  psql -v open_s=2 -f alerts.sql

\if :{?open_s}
\else
  \set open_s 300
\endif

SELECT what, round(value) AS value, ring_above, CASE WHEN value > ring_above THEN 'RING' ELSE 'ok' END AS alarm
FROM (VALUES
  ('oldest open transaction, seconds',
   (SELECT extract(epoch FROM max(now() - xact_start)) FROM pg_stat_activity
     WHERE backend_type = 'client backend' AND pid <> pg_backend_pid()), :open_s),
  ('longest wait for a lock, seconds',
   (SELECT extract(epoch FROM max(now() - waitstart)) FROM pg_locks WHERE NOT granted), 10),
  ('connections, % of max_connections',
   (SELECT 100.0 * count(*) / current_setting('max_connections')::int FROM pg_stat_activity
     WHERE backend_type = 'client backend'), 80),
  ('WAL kept for a slot, MB',
   (SELECT max(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)) / 1048576 FROM pg_replication_slots), 1024),
  ('a replica is behind, seconds',
   (SELECT extract(epoch FROM max(replay_lag)) FROM pg_stat_replication), 60),
  ('oldest transaction id, millions',
   (SELECT max(age(datfrozenxid)) / 1000000.0 FROM pg_database), 500)
) AS numbers (what, value, ring_above);
