-- Chapter 9: readings for 1 September to 28 November 2026 (89 days, 4.27 million rows) in one plain table, with
-- chapter 7's BRIN index. The retention policy: keep two full months and the current one.
SET client_min_messages TO warning;
SELECT setseed(0.37);
CREATE TABLE readings (
  meter_id integer       NOT NULL,
  read_at  timestamptz   NOT NULL,
  kwh      numeric(8, 3) NOT NULL
);
INSERT INTO readings
SELECT m, timestamptz '2026-09-01 00:00+05:30' + s * interval '30 minutes',
       round((0.2 + random() * 0.6 + CASE WHEN (s % 48) BETWEEN 36 AND 45 THEN 0.5 ELSE 0 END)::numeric, 3)
FROM generate_series(0, 89 * 48 - 1) AS s, generate_series(1, 1000) AS m
ORDER BY s, m;
CREATE INDEX readings_read_at_brin ON readings USING brin (read_at);
VACUUM ANALYZE readings;
