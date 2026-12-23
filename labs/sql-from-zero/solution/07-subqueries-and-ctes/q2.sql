-- q2 (task almost_full): return how many trips were at least 90% full: one number. (The confirmed bookings are
--   at least 0.9 times the seats of the bus.)
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/07-subqueries-and-ctes && psql -f q2.sql

WITH sold AS (
  SELECT t.id, bu.seats, COUNT(b.id) AS confirmed
  FROM trips t
  JOIN buses bu ON bu.id = t.bus_id
  LEFT JOIN bookings b ON b.trip_id = t.id AND b.status = 'confirmed'
  GROUP BY t.id, bu.seats
)
SELECT COUNT(*)
FROM sold
WHERE confirmed >= 0.9 * seats;
