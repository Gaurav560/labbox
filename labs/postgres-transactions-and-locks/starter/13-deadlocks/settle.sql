-- Chapter 13: settle(p_from, p_to, p_amount) moves money between two wallets at month end: a franchise counter's
-- float and a consumer's wallet, in either direction. Several settlement workers run at once.
-- Load it (again after every change) with:  psql -f settle.sql
CREATE OR REPLACE FUNCTION settle(p_from integer, p_to integer, p_amount integer) RETURNS void AS $$
BEGIN
  -- TODO (task ordered_updates): two workers settling the same pair in opposite directions lock the two rows in
  --   opposite orders and deadlock. Lock both wallets first, always in the same order (by meter_id), then update.
  UPDATE wallets SET balance_paise = balance_paise - p_amount WHERE meter_id = p_from;
  PERFORM pg_sleep(0.5);  -- the worker writes its audit line to the bank's file
  UPDATE wallets SET balance_paise = balance_paise + p_amount WHERE meter_id = p_to;
END;
$$ LANGUAGE plpgsql;
