-- Chapter 13: which two wallets did last night's deadlock fight over? The answer is in the server's log.
-- Run it from this folder with:  psql -f deadlock.sql

-- TODO (task read_deadlock): read the log (pg_read_file('log/postgresql.log')), find the deadlock report, and answer
--   with one row: meter_a, meter_b (the two meter_ids, smaller first).
