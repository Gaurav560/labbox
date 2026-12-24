-- Chapter 11: the recharge API's credit function and the credit desk's emergency credits, as they are today.
SET client_min_messages TO warning;
UPDATE meters SET consumer_id = 2210 WHERE id = 41877;  -- Ojas Sawant has two meters (chapter 10)
CREATE TABLE emergency_credits (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  meter_id     integer     NOT NULL REFERENCES meters(id),
  consumer_id  integer     NOT NULL REFERENCES consumers(id),
  amount_paise integer     NOT NULL,
  granted_at   timestamptz NOT NULL DEFAULT now(),
  repaid       boolean     NOT NULL DEFAULT false
);
CREATE ROLE recharge_api LOGIN PASSWORD 'labpass';
CREATE ROLE credit_desk LOGIN PASSWORD 'labpass';
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO recharge_api, credit_desk;
REVOKE INSERT, UPDATE ON emergency_credits FROM recharge_api;  -- only the credit desk writes emergency credits
