-- Chapter 2: the meter feed now keeps each faulty meter's last firmware report (a few kB of text) in meters, and
-- 5,000 recharges arrived after the last ANALYZE (so the planner's row estimate is a little out of date).
SET client_min_messages TO warning;
CREATE EXTENSION IF NOT EXISTS pageinspect;
SELECT setseed(0.23);
ALTER TABLE meters ADD COLUMN diagnostics text;
UPDATE meters
   SET diagnostics = 'firmware 4.2.' || (id % 9) || E'\nboard ' || serial || E'\n'
       || (SELECT string_agg('reg' || lpad(g::text, 3, '0') || '=' || md5(id::text || '-' || g), E'\n')
             FROM generate_series(1, 90) AS g)
 WHERE id % 10 = 3;
VACUUM ANALYZE meters;
INSERT INTO recharges (meter_id, amount_paise, channel, status, created_at)
SELECT 1 + (random() * 49999)::int, 50000, 'upi', 'success',
       timestamptz '2026-11-28 18:00+05:30' + n * interval '1 second'
FROM generate_series(1, 5000) AS n;
