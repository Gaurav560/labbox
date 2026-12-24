-- Chapter 19: an account for the regulator's auditor. Run it from this folder with:  psql -f roles.sql

-- TODO (task readonly_role): the role auditor, which can log in, read every table of Gridpay (those created later too)
--   and change nothing. Postgres has a predefined role for exactly that. No password in this file: set it by hand with
--   psql -c '\password auditor'   (type labpass twice).
