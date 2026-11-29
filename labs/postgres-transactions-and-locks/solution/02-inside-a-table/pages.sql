-- Chapter 2: how many pages do recharges and meters fill, and how many rows fit on a page?
-- Run it from this folder with:  psql -f pages.sql

-- Real numbers, measured now: pg_class's relpages and reltuples are estimates from the last VACUUM or ANALYZE.
SELECT 'recharges' AS table_name,
       pg_relation_size('recharges') / 8192 AS pages,
       count(*) AS rows,
       round(count(*)::numeric / (pg_relation_size('recharges') / 8192), 1) AS rows_per_page
FROM recharges
UNION ALL
SELECT 'meters',
       pg_relation_size('meters') / 8192,
       count(*),
       round(count(*)::numeric / (pg_relation_size('meters') / 8192), 1)
FROM meters;
