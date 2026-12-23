-- q1 (task above_average): list the routes that are longer than the average route: id and distance_km, by id.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/07-subqueries-and-ctes && psql -f q1.sql

SELECT id, distance_km
FROM routes
WHERE distance_km > (SELECT AVG(distance_km) FROM routes)
ORDER BY id;
