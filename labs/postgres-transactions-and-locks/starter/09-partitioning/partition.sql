-- Chapter 9: turn readings into a table partitioned by month. Run it from this folder with:  psql -f partition.sql

-- TODO (task partition_readings):
--   1. CREATE TABLE readings_p (same three columns as readings) PARTITION BY RANGE (read_at);
--   2. One partition per month, September to December 2026, months in India time (bounds like
--      '2026-09-01 00:00+05:30'): CREATE TABLE readings_2026_09 PARTITION OF readings_p FOR VALUES FROM (...) TO (...);
--   3. Copy every reading into it, and give it chapter 7's BRIN index on read_at.
--   4. In one transaction, rename readings to readings_old and readings_p to readings.
