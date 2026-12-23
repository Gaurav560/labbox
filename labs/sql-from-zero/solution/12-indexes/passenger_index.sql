-- passenger_index (task index_passenger): make "all searches of one passenger" fast, with an index on the table
--   searches.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/12-indexes && psql -f passenger_index.sql

CREATE INDEX searches_passenger_idx ON searches (passenger_id);
