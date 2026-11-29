-- Chapter 20: what stops tonight from happening again. Run it from this folder with:  psql -f prevent.sql

ALTER DATABASE gridpay SET idle_in_transaction_session_timeout = '60s';
-- A recharge that cannot get its row lock within 3 seconds fails, and the app retries or reports it.
ALTER ROLE recharge_api SET lock_timeout = '3s';
