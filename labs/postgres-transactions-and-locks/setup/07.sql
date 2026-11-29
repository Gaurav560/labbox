-- Chapter 7: half-hourly readings from 1,000 feeder-head meters for 60 days (2.88 million rows, written in time order,
-- as the meter feed delivers them), and meter events as JSON.
SET client_min_messages TO warning;
SELECT setseed(0.31);
CREATE TABLE readings (
  meter_id integer       NOT NULL,
  read_at  timestamptz   NOT NULL,
  kwh      numeric(8, 3) NOT NULL
);
INSERT INTO readings
SELECT m, timestamptz '2026-09-30 00:00+05:30' + s * interval '30 minutes',
       round((0.2 + random() * 0.6 + CASE WHEN (s % 48) BETWEEN 36 AND 45 THEN 0.5 ELSE 0 END)::numeric, 3)
FROM generate_series(0, 60 * 48 - 1) AS s, generate_series(1, 1000) AS m  -- evenings (18:00 to 23:00) use more
ORDER BY s, m;  -- in time order, as the meter feed delivers them
CREATE TABLE meter_events (
  id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  meter_id integer     NOT NULL,
  at       timestamptz NOT NULL,
  payload  jsonb       NOT NULL
);
INSERT INTO meter_events (meter_id, at, payload)
SELECT 1 + (random() * 49999)::int, timestamptz '2026-09-30 00:00+05:30' + random() * interval '60 days',
       CASE WHEN random() < 0.002 THEN jsonb_build_object('type', 'tamper', 'cover', 'opened', 'firmware', '4.2.' || (n % 9))
            WHEN random() < 0.30 THEN jsonb_build_object('type', 'low_balance', 'balance_paise', (random() * 5000)::int)
            ELSE jsonb_build_object('type', 'heartbeat', 'signal_dbm', -60 - (random() * 40)::int) END
FROM generate_series(1, 300000) AS n;
VACUUM ANALYZE readings;
VACUUM ANALYZE meter_events;
ANALYZE recharges;
