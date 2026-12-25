-- trip_search_index (task index_trip_search): make the search for one route and one date fast, and also the
--   search for one route and a whole week, with one index on the table searches.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/12-indexes && psql -f trip_search_index.sql

CREATE INDEX searches_trip_idx ON searches (from_city_id, to_city_id, travel_date);
