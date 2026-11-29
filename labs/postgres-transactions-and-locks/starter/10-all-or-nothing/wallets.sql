-- Chapter 10: no wallet below zero, ever. Run it from this folder with:  psql -f wallets.sql
SELECT meter_id, balance_paise FROM wallets WHERE balance_paise < 0;

-- TODO (task no_negative): the old app left one wallet below zero (it took one recharge's fee twice). Set that
--   balance to 0 (Gridpay takes the loss), then make the database itself refuse any negative balance.
