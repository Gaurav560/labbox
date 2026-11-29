-- Chapter 11: run grant_emergency at the isolation level that cannot break its rule. Run it with:  psql -f isolation.sql

-- Every new session of credit_desk starts its transactions SERIALIZABLE; its service retries on SQLSTATE 40001.
ALTER ROLE credit_desk SET default_transaction_isolation = 'serializable';
