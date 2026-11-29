-- Chapter 20: what stops tonight from happening again. Run it from this folder with:  psql -f prevent.sql

-- TODO (task capstone_prevent): forgotten transactions on gridpay end by themselves within a minute; and a recharge
--   that waits for a lock gives up after a few seconds (a setting on the recharge_api role) instead of hanging.
