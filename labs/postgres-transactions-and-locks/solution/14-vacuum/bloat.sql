-- Chapter 14: which tables carry dead row versions? Run it from this folder with:  psql -f bloat.sql
SELECT relname                                                                AS table_name,
       n_live_tup                                                             AS live,
       n_dead_tup                                                             AS dead,
       round(100.0 * n_dead_tup / nullif(n_live_tup + n_dead_tup, 0), 1)      AS dead_pct,
       pg_size_pretty(pg_relation_size(relid))                                AS size,
       last_autovacuum
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC;
