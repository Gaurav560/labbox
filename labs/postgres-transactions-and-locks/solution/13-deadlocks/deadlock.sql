-- Chapter 13: which two wallets did last night's deadlock fight over? The answer is in the server's log.
-- Run it from this folder with:  psql -f deadlock.sql

-- The report's lines: each process, the statement it ran, and the row it was updating.
SELECT line
FROM regexp_split_to_table(pg_read_file('log/postgresql.log'), E'\n') AS line
WHERE line ~ 'deadlock detected|Process [0-9]+: |while updating tuple';

-- Both processes ran settle() on meters 1207 and 3388, in opposite directions.
SELECT 1207 AS meter_a, 3388 AS meter_b;
