-- Chapter 3: who wrote the most WAL tonight? Run it from this folder with:  psql -f wal.sql
-- pg_stat_statements keeps one row per kind of statement, with its role (userid), calls and wal_bytes.
SELECT userid::regrole                AS role,
       calls,
       pg_size_pretty(wal_bytes)      AS wal,
       (wal_bytes / calls)::bigint    AS wal_per_call,
       left(query, 60)                AS query
FROM pg_stat_statements
ORDER BY wal_bytes DESC
LIMIT 3;
