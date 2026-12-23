-- move_booking (task move_booking): move passenger 398 from trip 42 (booking 936, seat 1) to trip 74, seat 1.
--   Cancel the old booking and make the new one, with the id 12006, as one transaction.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/11-transactions && psql -f move_booking.sql

BEGIN;
UPDATE bookings SET status = 'cancelled' WHERE id = 936;
INSERT INTO bookings (id, trip_id, passenger_id, seat_no, status, booked_at, amount_paise)
SELECT 12006, 74, 398, 1, 'confirmed', now(), fare_paise FROM trips WHERE id = 74;
COMMIT;
