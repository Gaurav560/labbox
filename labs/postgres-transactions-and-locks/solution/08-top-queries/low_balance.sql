-- Chapter 8: the low-balance page for Satara (circle 3) as ONE query. page.py uses it as soon as it holds a query.
-- Run it from this folder with:  psql -f low_balance.sql
SELECT m.serial, c.name, c.phone, w.balance_paise
FROM meters m
JOIN consumers c ON c.id = m.consumer_id
JOIN wallets w ON w.meter_id = m.id
WHERE c.circle_id = 3 AND w.balance_paise < 5000
ORDER BY m.serial;
