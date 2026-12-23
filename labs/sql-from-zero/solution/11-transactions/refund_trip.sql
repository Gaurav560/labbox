-- refund_trip (task refund_trip): the operator has called off trip 100. Cancel its bookings in one transaction,
--   and delete none of them.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/11-transactions && psql -f refund_trip.sql

BEGIN;
UPDATE bookings SET status = 'cancelled' WHERE trip_id = 100 AND status = 'confirmed';
COMMIT;
