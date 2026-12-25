-- weekend_index (task index_weekend): the screen "who is still looking?" shows the 50 newest searches for one route and
--   three days. Let Postgres read at most 100 pages for it, whatever the route and the days are.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/12-indexes && psql -f weekend_index.sql

-- First the two cities, so the searches of one route stand together. Then the time: Postgres begins with the newest search
-- and can stop after 50. The date comes last. There it is tested in the index, before a row is fetched from the table.
CREATE INDEX searches_weekend_idx ON searches (from_city_id, to_city_id, searched_at, travel_date);
