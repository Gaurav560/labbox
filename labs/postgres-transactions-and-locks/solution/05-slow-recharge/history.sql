-- Chapter 5: the recharge history page, for meter 4242, with its plan. Run it from this folder with:  psql -f history.sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, amount_paise, channel, status, created_at
FROM recharges
WHERE meter_id = 4242
ORDER BY created_at DESC
LIMIT 20;
