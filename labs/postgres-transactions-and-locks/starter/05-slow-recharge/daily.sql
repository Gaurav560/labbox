-- Chapter 5: yesterday's successful recharges and the money they brought, for the morning report (India time).
-- Run it from this folder with:  psql -f daily.sql
-- TODO (task plan_read): there is an index on created_at (recharges_created_at_idx), yet this reads the whole table.
--   Read its plan (EXPLAIN ANALYZE), then rewrite the WHERE so the index can be used, with the same answer.
SELECT count(*) AS recharges, sum(amount_paise) / 100 AS rupees
FROM recharges
WHERE status = 'success'
  AND (created_at AT TIME ZONE 'Asia/Kolkata')::date = '2026-11-27';
