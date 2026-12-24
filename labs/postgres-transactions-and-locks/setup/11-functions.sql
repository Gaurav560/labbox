-- Chapter 11: credit(meter, amount) adds a successful recharge to a wallet. It is how the recharge API does it today:
-- read the balance, ask the payment gateway to confirm (about 200 ms), write the new balance.
CREATE OR REPLACE FUNCTION credit(p_meter integer, p_amount integer) RETURNS bigint AS $$
DECLARE
  v_balance bigint;
BEGIN
  -- TODO (task lost_update): two credits for the same meter at the same moment lose one of them. Make this read
  --   lock the wallet's row until the transaction ends, so that a second credit waits and then reads the new balance.
  SELECT balance_paise INTO v_balance FROM wallets WHERE meter_id = p_meter;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'no wallet for meter %', p_meter;
  END IF;
  PERFORM pg_sleep(0.2);  -- the payment gateway confirms the payment
  UPDATE wallets SET balance_paise = v_balance + p_amount, updated_at = now() WHERE meter_id = p_meter;
  RETURN v_balance + p_amount;
END;
$$ LANGUAGE plpgsql;
-- Chapter 11: grant_emergency(meter) gives ₹100 of emergency credit when a balance runs out at night. The rule: one
-- open emergency credit per consumer, whichever of their meters asks. The credit desk's service calls it.
CREATE OR REPLACE FUNCTION grant_emergency(p_meter integer) RETURNS bigint AS $$
DECLARE
  v_consumer integer;
  v_id bigint;
BEGIN
  SELECT consumer_id INTO v_consumer FROM meters WHERE id = p_meter;
  IF EXISTS (SELECT 1 FROM emergency_credits WHERE consumer_id = v_consumer AND NOT repaid) THEN
    RAISE EXCEPTION 'consumer % already has an open emergency credit', v_consumer;
  END IF;
  PERFORM pg_sleep(0.3);  -- the risk service approves the credit
  INSERT INTO emergency_credits (meter_id, consumer_id, amount_paise) VALUES (p_meter, v_consumer, 10000)
  RETURNING id INTO v_id;
  RETURN v_id;
END;
$$ LANGUAGE plpgsql;
