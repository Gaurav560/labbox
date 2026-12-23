-- q2 (task running_total): return the confirmed revenue of each day of November, by the day the trip leaves,
--   with a running total: day, revenue_paise and running_total, by day.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/08-window-functions && psql -f q2.sql

SELECT t.departs_at::date AS day,
       SUM(b.amount_paise) AS revenue_paise,
       SUM(SUM(b.amount_paise)) OVER (ORDER BY t.departs_at::date) AS running_total
FROM bookings b
JOIN trips t ON t.id = b.trip_id
WHERE b.status = 'confirmed'
GROUP BY day
ORDER BY day;
