-- Chapter 5: yesterday's successful recharges and the money they brought, for the morning report (India time).
-- Run it from this folder with:  psql -f daily.sql
-- A range on the column itself can use the index; a function of the column cannot.
SELECT count(*) AS recharges, sum(amount_paise) / 100 AS rupees
FROM recharges
WHERE status = 'success'
  AND created_at >= '2026-11-27 00:00+05:30'
  AND created_at <  '2026-11-28 00:00+05:30';
