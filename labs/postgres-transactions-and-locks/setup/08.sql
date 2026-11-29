-- Chapter 8: the History tab's index from chapter 5 is in place; pg_stat_statements is on; the office app has a role.
SET client_min_messages TO warning;
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
CREATE INDEX recharges_meter_created_idx ON recharges (meter_id, created_at DESC);
CREATE ROLE reports LOGIN PASSWORD 'labpass';
GRANT SELECT ON ALL TABLES IN SCHEMA public TO reports;
ALTER ROLE reports SET work_mem = '32MB';
ANALYZE;
