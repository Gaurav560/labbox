-- Chapter 11: run grant_emergency at the isolation level that cannot break its rule. Run it with:  psql -f isolation.sql

-- TODO (task serializable_retry): every transaction of the role credit_desk must run SERIALIZABLE, and only that role's:
--   its service (desk.py) tries again when a transaction fails with SQLSTATE 40001, serialization_failure. The recharge
--   API does not.
