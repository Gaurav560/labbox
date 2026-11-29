-- Chapter 5: a million recharges. The daily collection report has an index on created_at; the recharge history page
-- has none for meter_id (last week's "clean-up of unused indexes" removed it).
SET client_min_messages TO warning;
CREATE INDEX recharges_created_at_idx ON recharges (created_at);
ANALYZE recharges;
