-- q2 (task q_top_item): find the busiest route: its route_id and its number of confirmed bookings. Only the top
--   one.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/06-totals && psql -f q2.sql

SELECT t.route_id, COUNT(*) AS bookings
FROM bookings b
JOIN trips t ON t.id = b.trip_id
WHERE b.status = 'confirmed'
GROUP BY t.route_id
ORDER BY bookings DESC
LIMIT 1;
