-- Chapter 3: how much WAL does one recharge write, and what is in it? Run it from this folder with:  psql -f measure.sql
SET synchronous_commit = on;  -- so the WAL is on disk before we read it back
SELECT pg_current_wal_insert_lsn() AS before \gset
INSERT INTO recharges (meter_id, amount_paise, channel, status, created_at)
VALUES (4242, 50000, 'upi', 'success', '2026-11-28 23:41+05:30');
SELECT pg_current_wal_insert_lsn() AS after \gset
SELECT pg_wal_lsn_diff(:'after', :'before') AS wal_bytes;
SELECT start_lsn, resource_manager, record_type, record_length, left(description, 50) AS description
FROM pg_get_wal_records_info(:'before', :'after');
