-- Chapter 9: turn readings into a table partitioned by month. Run it from this folder with:
--   psql -v ON_ERROR_STOP=1 -f partition.sql

-- TODO (task partition_readings): readings becomes a partitioned table, one partition per month.
--   1. A new table readings_p with the same three columns as readings, partitioned by read_at.
--   2. A partition for each month from September to December 2026 (readings_2026_09 to readings_2026_12). A month
--      starts at midnight in India.
--   3. Every reading copied into it, and chapter 7's BRIN index on read_at.
--   4. In one transaction, the swap: readings becomes readings_old, readings_p becomes readings.
