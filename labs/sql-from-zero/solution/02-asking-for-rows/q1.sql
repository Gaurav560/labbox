-- q1 (task q_paid_coffee): list the seat_no and passenger_id of every confirmed booking on trip 42, sorted by
--   seat_no.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/02-asking-for-rows && psql -f q1.sql

SELECT seat_no, passenger_id
FROM bookings
WHERE trip_id = 42 AND status = 'confirmed'
ORDER BY seat_no;
