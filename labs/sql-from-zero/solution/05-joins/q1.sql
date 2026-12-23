-- q1 (task route_names): list every route with the names of its two cities: id, from_city and to_city, by route
--   id.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/05-joins && psql -f q1.sql

SELECT r.id, f.name AS from_city, t.name AS to_city
FROM routes r
JOIN cities f ON f.id = r.from_city_id
JOIN cities t ON t.id = r.to_city_id
ORDER BY r.id;
