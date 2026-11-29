-- Chapter 3: the applications get their own roles, the meter feed writes readings, and last week someone turned
-- synchronous_commit off for the whole database "to make recharges faster".
SET client_min_messages TO warning;
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
CREATE EXTENSION IF NOT EXISTS pg_walinspect;
CREATE ROLE recharge_api LOGIN PASSWORD 'labpass';
CREATE ROLE meter_feed LOGIN PASSWORD 'labpass';
CREATE ROLE billing LOGIN PASSWORD 'labpass';
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO recharge_api, meter_feed, billing;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO recharge_api, meter_feed, billing;
-- Half-hourly energy use reported by each meter (chapter 7 and 9 make this table big).
CREATE TABLE readings (
  meter_id integer     NOT NULL REFERENCES meters(id),
  read_at  timestamptz NOT NULL,
  kwh      numeric(8, 3) NOT NULL
);
GRANT SELECT, INSERT ON readings TO meter_feed;
ALTER DATABASE gridpay SET synchronous_commit = off;
