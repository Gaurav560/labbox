-- Chapter 20: what stops tonight from happening again. Run it from this folder with:  psql -f prevent.sql

-- TODO (task capstone_prevent): on the database gridpay, a transaction that sits idle ends by itself after about a
--   minute. On the role recharge_api, a statement that waits for a lock gives up after a few seconds.
