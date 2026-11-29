-- Chapter 14: which tables carry dead row versions? Run it from this folder with:  psql -f bloat.sql

-- TODO (task find_bloat): one row per table (pg_stat_user_tables), the most dead row versions first, with six columns:
--   table_name, live (n_live_tup), dead (n_dead_tup), dead_pct (dead as a percentage of live + dead, 1 decimal),
--   size (pg_relation_size, readable), last_autovacuum
