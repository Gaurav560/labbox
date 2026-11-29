-- Chapter 10: transfer(from_meter, to_meter, amount_paise) moves money from one meter's wallet to another's and
-- records it in transfers. All or nothing: if any part fails, nothing may change.
-- Load it (again after every change) with:  psql -f transfer.sql      Try it with:  SELECT transfer(2210, 41877, 1500);
CREATE OR REPLACE FUNCTION transfer(p_from integer, p_to integer, p_amount integer) RETURNS void AS $$
BEGIN
  -- TODO (task atomic_transfer): take the amount from p_from's wallet, add it to p_to's, insert a row in transfers.
  --   Raise an exception when a wallet does not exist; the CHECK constraint refuses an overdraft by itself.
  RAISE EXCEPTION 'transfer is not written yet';
END;
$$ LANGUAGE plpgsql;
