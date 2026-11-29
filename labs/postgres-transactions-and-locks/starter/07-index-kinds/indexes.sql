-- Chapter 7: the right index for each job. Run it from this folder with:  psql -f indexes.sql

-- TODO (task partial_index): an index for the refund desk's queue (refunds.sql) that holds only the failed
--   recharges, newest first: 4% of the table, not all of it.

-- TODO (task brin_readings): an index for the hourly grid load (grid_load.sql). readings has 2.88 million rows that
--   arrive in time order and are never updated: use the kind of index that stores one summary per block range.
