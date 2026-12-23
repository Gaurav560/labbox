-- q2 (task first_trips): return the first five trips by id: their id and departs_at, lowest id first.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/01-why-databases && psql -f q2.sql

SELECT id, departs_at
FROM trips
ORDER BY id
LIMIT 5;
