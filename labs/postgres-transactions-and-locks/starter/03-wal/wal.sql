-- Chapter 3: who wrote the most WAL tonight? Run it from this folder with:  psql -f wal.sql
-- pg_stat_statements keeps one row per kind of statement, with its role (userid), calls and wal_bytes.

-- TODO (task wal_bytes): the three statements that wrote the most WAL, the most first, with five columns:
--   role (userid::regrole), calls, wal (wal_bytes made readable), wal_per_call (whole bytes per call), query
