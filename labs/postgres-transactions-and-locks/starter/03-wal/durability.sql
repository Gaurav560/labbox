-- Chapter 3: make every recharge durable again. Run it from this folder with:  psql -f durability.sql
-- Where is synchronous_commit set now? (role and database settings live in pg_db_role_setting)
SELECT coalesce(r.rolname, '(every role)') AS role, coalesce(d.datname, '(every database)') AS database, s.setconfig
FROM pg_db_role_setting s
LEFT JOIN pg_roles r ON r.oid = s.setrole
LEFT JOIN pg_database d ON d.oid = s.setdatabase;

-- TODO (task commit_setting): synchronous_commit must be on for money (recharge_api, billing): remove the setting
--   from the gridpay database. Only the meter feed may keep it off, for its own role.
