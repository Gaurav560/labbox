-- Chapter 10: moving a balance between meters (a consumer who moves house), the log of such transfers, and the
-- damage the old app left: one wallet below zero, and two meters the story needs.
SET client_min_messages TO warning;
CREATE TABLE transfers (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  from_meter   integer     NOT NULL REFERENCES meters(id),
  to_meter     integer     NOT NULL REFERENCES meters(id),
  amount_paise integer     NOT NULL CHECK (amount_paise > 0),
  created_at   timestamptz NOT NULL DEFAULT now()
);
UPDATE wallets SET balance_paise = -2500 WHERE meter_id = 3171;  -- the old app took one recharge's fee twice
UPDATE wallets SET balance_paise = 80000 WHERE meter_id = 2210;  -- Ojas Sawant's old flat
UPDATE wallets SET balance_paise = 1200  WHERE meter_id = 41877; -- the new flat's meter, now in Ojas's name too
UPDATE meters SET consumer_id = 2210 WHERE id = 41877;
UPDATE wallets SET balance_paise = 800   WHERE meter_id = 4;     -- a meter that is nearly empty
-- A meter installed this morning: its wallet is created on its first recharge, so it has none yet.
INSERT INTO meters (id, consumer_id, serial, tariff, installed_on) VALUES (50001, 12345, 'GP00050001', 'residential', '2026-11-29');
