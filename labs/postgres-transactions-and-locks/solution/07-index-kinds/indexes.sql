-- Chapter 7: the right index for each job. Run it from this folder with:  psql -f indexes.sql

-- Only the failed recharges (40,000 of a million): 896 kB instead of 30 MB for a full index on (status, created_at).
CREATE INDEX IF NOT EXISTS recharges_failed_idx ON recharges (created_at DESC) WHERE status = 'failed';

-- Readings arrive in time order: a BRIN index keeps the lowest and highest read_at of every 128 pages, 24 kB in all.
CREATE INDEX IF NOT EXISTS readings_read_at_brin ON readings USING brin (read_at);
