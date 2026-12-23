-- q1 (task longest_routes): return the three longest routes: id and distance_km, longest first. Equal
--   distances: the lower id first.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/03-sorting-and-shaping && psql -f q1.sql

SELECT id, distance_km
FROM routes
ORDER BY distance_km DESC, id
LIMIT 3;
