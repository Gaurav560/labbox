-- Chapter 18: how far behind is each replica? Run it on the primary:  psql -f lag.sql
SELECT application_name, state,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)) AS behind,
       write_lag, flush_lag, replay_lag
FROM pg_stat_replication;
