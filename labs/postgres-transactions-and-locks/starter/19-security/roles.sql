-- Chapter 19: an account for the regulator's auditor. Run it from this folder with:  psql -f roles.sql

-- TODO (task readonly_role): a login role auditor (password labpass) that can read every table in Gridpay, including
--   tables created later, and change nothing. Postgres has a predefined role for exactly that: grant it.
