-- Chapter 9: turn readings into a table partitioned by month. Run it from this folder with:  psql -f partition.sql
CREATE TABLE readings_p (
  meter_id integer       NOT NULL,
  read_at  timestamptz   NOT NULL,
  kwh      numeric(8, 3) NOT NULL
) PARTITION BY RANGE (read_at);

-- Months in India time: without the offset, the bounds would be UTC midnights, 05:30 in India.
CREATE TABLE readings_2026_09 PARTITION OF readings_p FOR VALUES FROM ('2026-09-01 00:00+05:30') TO ('2026-10-01 00:00+05:30');
CREATE TABLE readings_2026_10 PARTITION OF readings_p FOR VALUES FROM ('2026-10-01 00:00+05:30') TO ('2026-11-01 00:00+05:30');
CREATE TABLE readings_2026_11 PARTITION OF readings_p FOR VALUES FROM ('2026-11-01 00:00+05:30') TO ('2026-12-01 00:00+05:30');
CREATE TABLE readings_2026_12 PARTITION OF readings_p FOR VALUES FROM ('2026-12-01 00:00+05:30') TO ('2027-01-01 00:00+05:30');

INSERT INTO readings_p SELECT * FROM readings;
-- An index on the partitioned table is created on every partition, present and future.
CREATE INDEX readings_p_read_at_brin ON readings_p USING brin (read_at);

BEGIN;
ALTER TABLE readings RENAME TO readings_old;
ALTER TABLE readings_p RENAME TO readings;
COMMIT;
ANALYZE readings;
