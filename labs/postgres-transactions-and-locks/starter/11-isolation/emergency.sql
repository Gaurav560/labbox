-- Chapter 11: grant_emergency(meter) gives ₹100 of emergency credit when a balance runs out at night. The rule: one
-- open emergency credit per consumer, whichever of their meters asks. The credit desk's service calls it.
-- (Already loaded; to reload:  psql -f emergency.sql)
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
