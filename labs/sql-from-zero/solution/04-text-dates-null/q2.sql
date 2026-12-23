-- q2 (task missing_emails): return how many passengers have no email address: one number.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/04-text-dates-null && psql -f q2.sql

SELECT COUNT(*)
FROM passengers
WHERE email IS NULL;
