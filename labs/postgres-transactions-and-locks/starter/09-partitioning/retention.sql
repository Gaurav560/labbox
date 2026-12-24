-- Chapter 9: the retention policy keeps two full months and the current one. Run it with:  psql -f retention.sql

-- TODO (task drop_old): remove September's readings without a DELETE: its partition leaves the table and is deleted.
--   Then delete readings_old too, once you are sure that the new table has everything.
