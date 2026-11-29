-- Chapter 9: the retention policy keeps two full months and the current one. Run it with:  psql -f retention.sql

-- TODO (task drop_old): remove September's readings, without a DELETE: detach September's partition, then drop it.
--   Then drop readings_old too, once you are sure the new table has everything.
