-- Chapter 9: the retention policy keeps two full months and the current one. Run it with:  psql -f retention.sql

-- September leaves the table (a catalog change, no rows touched), then its file is deleted.
ALTER TABLE readings DETACH PARTITION readings_2026_09;
DROP TABLE readings_2026_09;
-- The old plain table is no longer needed.
DROP TABLE readings_old;
