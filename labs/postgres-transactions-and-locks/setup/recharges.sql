-- Fills recharges with :n rows between 1 June and 28 November 2026, seeded so every learner gets the same rows.
-- A few busy commercial meters recharge far more often than the rest, as in real life.
SET client_min_messages TO warning;
SELECT setseed(0.17);
INSERT INTO recharges (meter_id, amount_paise, channel, status, created_at)
SELECT CASE WHEN r1 < 0.02 THEN 7 * (1 + (r2 * 200)::int) ELSE 1 + (r2 * 49999)::int END,
       (ARRAY[10000, 20000, 20000, 50000, 50000, 100000, 200000])[1 + (r3 * 6)::int],
       (ARRAY['upi', 'upi', 'upi', 'upi', 'card', 'netbanking', 'counter'])[1 + (r4 * 6)::int],
       CASE WHEN r5 < 0.95 THEN 'success' WHEN r5 < 0.99 THEN 'failed' ELSE 'refunded' END,
       timestamptz '2026-06-01 00:00+05:30' + (n::float8 / :n) * interval '180 days' + r6 * interval '10 minutes'
FROM (SELECT n, random() AS r1, random() AS r2, random() AS r3, random() AS r4, random() AS r5, random() AS r6
      FROM generate_series(1, :n) AS n) AS g;
SELECT pg_stat_force_next_flush();  -- see the end of base.sql: do now what autovacuum would do a minute later
VACUUM ANALYZE recharges;
