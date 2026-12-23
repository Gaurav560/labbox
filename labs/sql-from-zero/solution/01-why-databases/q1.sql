-- q1 (task count_cities): return how many cities Safar serves: one number.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/01-why-databases && psql -f q1.sql

SELECT COUNT(*) FROM cities;
