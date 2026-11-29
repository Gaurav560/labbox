-- Chapter 7: the grid's load for one hour, all 1,000 feeder-head meters together. Run it with:  psql -f grid_load.sql
EXPLAIN ANALYZE
SELECT round(sum(kwh)) AS kwh, count(*)
FROM readings
WHERE read_at >= '2026-11-27 19:00+05:30' AND read_at < '2026-11-27 20:00+05:30';
