-- Chapter 11: run grant_emergency at the isolation level that cannot break its rule. Run it with:  psql -f isolation.sql

-- TODO (task serializable_retry): every transaction of the credit_desk role must run SERIALIZABLE. (Its service already
--   retries a transaction that fails with SQLSTATE 40001, serialization_failure.)
