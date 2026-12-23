-- q1 (task rank_operators): rank the operators by confirmed revenue: operator, revenue_paise and rank (1 = the
--   most), by rank.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/08-window-functions && psql -f q1.sql

SELECT bu.operator, SUM(b.amount_paise) AS revenue_paise,
       RANK() OVER (ORDER BY SUM(b.amount_paise) DESC) AS rank
FROM bookings b
JOIN trips t ON t.id = b.trip_id
JOIN buses bu ON bu.id = t.bus_id
WHERE b.status = 'confirmed'
GROUP BY bu.operator
ORDER BY rank;
