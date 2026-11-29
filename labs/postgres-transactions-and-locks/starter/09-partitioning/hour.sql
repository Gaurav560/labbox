-- Chapter 9: one hour of the grid's load, and which tables Postgres reads for it. Run it with:  psql -f hour.sql
EXPLAIN (ANALYZE, COSTS OFF)
SELECT round(sum(kwh)) AS kwh
FROM readings
WHERE read_at >= '2026-11-27 19:00+05:30' AND read_at < '2026-11-27 20:00+05:30';
