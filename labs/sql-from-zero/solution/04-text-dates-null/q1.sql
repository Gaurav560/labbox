-- q1 (task night_trips): list the trips that leave at 21:00 or later on 15 November 2026: id and departs_at,
--   earliest first. Equal times: the lower id first.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/04-text-dates-null && psql -f q1.sql

SELECT id, departs_at
FROM trips
WHERE departs_at >= '2026-11-15 21:00' AND departs_at < '2026-11-16'
ORDER BY departs_at, id;
