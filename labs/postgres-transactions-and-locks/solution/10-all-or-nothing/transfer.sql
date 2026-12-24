-- Chapter 10: transfer(from_meter, to_meter, amount_paise) moves money from one meter's wallet to another's and
-- records it in transfers. All or nothing: if any part fails, nothing may change.
-- Load it (again after every change) with:  psql -f transfer.sql      Try it with:  SELECT transfer(2210, 41877, 80000);
CREATE OR REPLACE FUNCTION transfer(p_from integer, p_to integer, p_amount integer) RETURNS void AS $$
BEGIN
  UPDATE wallets SET balance_paise = balance_paise - p_amount, updated_at = now() WHERE meter_id = p_from;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'no wallet for meter %', p_from;
  END IF;
  UPDATE wallets SET balance_paise = balance_paise + p_amount, updated_at = now() WHERE meter_id = p_to;
  IF NOT FOUND THEN
    RAISE EXCEPTION 'no wallet for meter %', p_to;  -- undoes the first UPDATE too: the function is one transaction
  END IF;
  INSERT INTO transfers (from_meter, to_meter, amount_paise) VALUES (p_from, p_to, p_amount);
END;
$$ LANGUAGE plpgsql;
