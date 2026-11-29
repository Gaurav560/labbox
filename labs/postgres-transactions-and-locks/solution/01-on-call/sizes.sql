-- Chapter 1: how big is Gridpay? Run it from this folder with:  psql -f sizes.sql

-- One row per table, the biggest first. Order by the number, not by the pretty text.
SELECT relname                                      AS table_name,
       pg_size_pretty(pg_relation_size(oid))       AS table_size,
       pg_size_pretty(pg_indexes_size(oid))        AS indexes_size,
       pg_size_pretty(pg_total_relation_size(oid)) AS total_size
FROM pg_class
WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace
ORDER BY pg_total_relation_size(oid) DESC;
