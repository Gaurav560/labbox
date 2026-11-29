-- Chapter 7: the refund desk's queue: the 50 most recent failed recharges. Run it with:  psql -f refunds.sql
EXPLAIN ANALYZE
SELECT id, meter_id, amount_paise, created_at
FROM recharges
WHERE status = 'failed'
ORDER BY created_at DESC
LIMIT 50;
