-- Chapter 3: make every recharge durable again. Run it from this folder with:  psql -f durability.sql
-- Where is synchronous_commit set now? (role and database settings live in pg_db_role_setting)
SELECT coalesce(r.rolname, '(every role)') AS role, coalesce(d.datname, '(every database)') AS database, s.setconfig
FROM pg_db_role_setting s
LEFT JOIN pg_roles r ON r.oid = s.setrole
LEFT JOIN pg_database d ON d.oid = s.setdatabase;

-- Money must survive a crash: back to the default (on) for everyone using gridpay.
ALTER DATABASE gridpay RESET synchronous_commit;
-- A lost reading is sent again by the meter, so the feed may trade a few in a crash for speed.
ALTER ROLE meter_feed SET synchronous_commit = off;
