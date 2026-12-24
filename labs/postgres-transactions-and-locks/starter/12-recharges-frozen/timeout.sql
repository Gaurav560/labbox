-- Chapter 12: make sure a forgotten transaction can never freeze recharges for long again. Run it with:
--   psql -f timeout.sql

-- TODO (task idle_timeout): every new session on the gridpay database is ended when it stays idle inside a transaction
--   for more than a minute. (A setting whose name starts with idle_in_transaction. Give the time a unit.)
