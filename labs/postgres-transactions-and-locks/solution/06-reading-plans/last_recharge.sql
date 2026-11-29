-- Chapter 6: the outage notice also needs each meter's last recharge. Run it from this folder with:
--   psql -f last_recharge.sql
-- One pass over recharges, joined to the 250 meters by a hash join; LEFT JOIN keeps a meter that never recharged.
SELECT m.serial, c.name, c.phone, max(r.created_at) AS last_recharge
FROM meters m
JOIN consumers c ON c.id = m.consumer_id
LEFT JOIN recharges r ON r.meter_id = m.id
WHERE m.substation_id = 5 AND m.feeder_id = 41
GROUP BY m.serial, c.name, c.phone
ORDER BY m.serial;
