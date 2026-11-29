-- Chapter 12: make sure a forgotten transaction can never freeze recharges for long again. Run it with:
--   psql -f timeout.sql

-- TODO (task idle_timeout): on the gridpay database, end any session that stays idle inside a transaction for more
--   than a minute (a setting that starts with idle_in_transaction).
