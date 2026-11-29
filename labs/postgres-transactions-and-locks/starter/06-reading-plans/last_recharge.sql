-- Chapter 6: the outage notice also needs each meter's last recharge. Run it from this folder with:
--   psql -f last_recharge.sql      (it takes several seconds: read its plan with EXPLAIN ANALYZE first)
-- TODO (task join_plan): the subquery in the SELECT runs once per meter, and each run reads every recharge. Rewrite
--   it as a join with GROUP BY, so recharges is read once. Same rows, same order.
SELECT m.serial, c.name, c.phone,
       (SELECT max(r.created_at) FROM recharges r WHERE r.meter_id = m.id) AS last_recharge
FROM meters m
JOIN consumers c ON c.id = m.consumer_id
WHERE m.substation_id = 5 AND m.feeder_id = 41
ORDER BY m.serial;
