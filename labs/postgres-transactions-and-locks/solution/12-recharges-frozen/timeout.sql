-- Chapter 12: make sure a forgotten transaction can never freeze recharges for long again. Run it with:
--   psql -f timeout.sql

-- New sessions on gridpay that sit idle inside a transaction for a minute are ended, and their locks released.
ALTER DATABASE gridpay SET idle_in_transaction_session_timeout = '60s';
