-- Chapter 11: credit(meter, amount) adds a successful recharge to a wallet. It is how the recharge API does it today:
-- read the balance, ask the payment gateway to confirm (about 200 ms), write the new balance.
-- Load it (again after every change) with:  psql -f credit.sql
CREATE OR REPLACE FUNCTION credit(p_meter integer, p_amount integer) RETURNS bigint AS $$
DECLARE
  v_balance bigint;
BEGIN
  -- FOR UPDATE locks the wallet's row until this transaction ends: a second credit for the same meter waits here,
  -- then reads the balance the first one wrote.
  SELECT balance_paise INTO v_balance FROM wallets WHERE meter_id = p_meter FOR UPDATE;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'no wallet for meter %', p_meter;
  END IF;
  PERFORM pg_sleep(0.2);  -- the payment gateway confirms the payment
  UPDATE wallets SET balance_paise = v_balance + p_amount, updated_at = now() WHERE meter_id = p_meter;
  RETURN v_balance + p_amount;
END;
$$ LANGUAGE plpgsql;
