-- Chapter 20: what brings Gridpay back tonight. Run it from this folder with:  psql -f fix.sql

-- The root of the lock chain: a support session idle in transaction since 01:40, holding meter 4242's row. It comes
-- first: the index build below waits for the recharges that wait for this session.
SELECT pg_terminate_backend(pid) FROM pg_stat_activity
WHERE application_name = 'psql-support' AND state = 'idle in transaction';
-- The History tab reads the whole table since the index was dropped at 22:00: build it back without blocking writes.
CREATE INDEX CONCURRENTLY IF NOT EXISTS recharges_meter_created_idx ON recharges (meter_id, created_at DESC);
