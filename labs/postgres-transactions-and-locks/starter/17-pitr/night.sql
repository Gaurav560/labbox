-- Chapter 17: tonight's work, replayed. Run it once, and ONLY when your WAL archive runs and your base backup exists:
--   psql -f night.sql
-- 02:10 recharges arrive as usual; 02:13 the support tool's "bulk fix" for one meter runs without its WHERE.
UPDATE wallets SET balance_paise = balance_paise + 50000, updated_at = now() WHERE meter_id IN (11, 22, 33, 44, 55);
INSERT INTO support_log (action, wallets, wallets_total)
SELECT 'before bulk fix', count(*), sum(balance_paise) FROM wallets;
SELECT pg_sleep(2);
DELETE FROM wallets;  -- meant: DELETE FROM wallets WHERE meter_id = 50001 AND balance_paise = 0
INSERT INTO support_log (action, wallets) SELECT 'bulk fix done', count(*) FROM wallets;
SELECT id, at, action, wallets, wallets_total FROM support_log ORDER BY id;
