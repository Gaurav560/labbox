-- Chapter 20: the recharge API's role, the History tab's statistics, and no index on recharges.meter_id (an
-- "unused index clean-up" removed it at 22:00).
SET client_min_messages TO warning;
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
CREATE ROLE recharge_api LOGIN PASSWORD 'labpass';
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO recharge_api;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO recharge_api;
SELECT pg_stat_statements_reset();
