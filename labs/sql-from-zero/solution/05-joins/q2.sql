-- q2 (task never_booked): list the passengers who have never booked anything: id and name, by id.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/05-joins && psql -f q2.sql

SELECT p.id, p.name
FROM passengers p
LEFT JOIN bookings b ON b.passenger_id = p.id
WHERE b.id IS NULL
ORDER BY p.id;
