-- Chapter 2: the firmware reports in meters.diagnostics are no longer needed (the meter vendor keeps them now).
-- Run it from this folder with:  psql -f reclaim.sql

-- Dropping a column only marks it as dropped: the old values stay in the table and its TOAST table.
ALTER TABLE meters DROP COLUMN diagnostics;
-- REPACK writes a new copy of the table without them, and frees the old files. It locks meters while it runs. (Up to
-- Postgres 18 the same command was called VACUUM FULL.)
REPACK meters;
SELECT pg_size_pretty(pg_relation_size('meters')) AS main,
       pg_size_pretty(pg_relation_size(reltoastrelid)) AS toast,
       pg_size_pretty(pg_total_relation_size('meters')) AS total
FROM pg_class WHERE relname = 'meters';
