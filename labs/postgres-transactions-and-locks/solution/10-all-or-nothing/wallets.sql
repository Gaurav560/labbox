-- Chapter 10: no wallet below zero, ever. Run it from this folder with:  psql -f wallets.sql
SELECT meter_id, balance_paise FROM wallets WHERE balance_paise < 0;

-- A constraint cannot be added while a row breaks it: repair the data first (Gridpay takes the loss).
UPDATE wallets SET balance_paise = 0 WHERE balance_paise < 0;
ALTER TABLE wallets ADD CONSTRAINT wallets_balance_not_negative CHECK (balance_paise >= 0);
