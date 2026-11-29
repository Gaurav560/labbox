-- Chapter 4: the monthly statement, as the reports role runs it, with its plan and timings.
-- Run it from this folder with:  PGUSER=reports psql -f statement.sql
EXPLAIN (ANALYZE, BUFFERS, COSTS OFF)
SELECT m.serial, r.created_at, r.amount_paise,
       sum(r.amount_paise) OVER (PARTITION BY r.meter_id ORDER BY r.created_at) AS running_total
FROM recharges r JOIN meters m ON m.id = r.meter_id
WHERE r.created_at >= '2026-11-01' AND r.created_at < '2026-12-01' AND r.status = 'success'
ORDER BY m.serial, r.created_at;
