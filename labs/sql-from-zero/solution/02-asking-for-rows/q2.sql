-- q2 (task q_count_refunds): return how many bookings were cancelled: one number, in a column named cancelled.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/02-asking-for-rows && psql -f q2.sql

SELECT COUNT(*) AS cancelled
FROM bookings
WHERE status = 'cancelled';
