-- one_seat (task one_seat_one_booking): make it impossible for two bookings to have the same seat on the same
--   trip.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/09-tables-and-constraints && psql -f one_seat.sql

ALTER TABLE bookings ADD CONSTRAINT one_booking_per_seat UNIQUE (trip_id, seat_no);
