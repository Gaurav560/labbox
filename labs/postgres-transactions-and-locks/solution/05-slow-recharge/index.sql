-- Chapter 5: make the recharge history page fast. Run it from this folder with:  psql -f index.sql

-- One meter's recharges, already in the page's order: no sort needed. CONCURRENTLY: recharges keep flowing meanwhile.
CREATE INDEX CONCURRENTLY recharges_meter_created_idx ON recharges (meter_id, created_at DESC);
