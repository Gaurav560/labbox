-- Chapter 10: how the old support tool moved a balance when a consumer changed flats (do not use it).
-- Ojas Sawant moves from meter 2210 to meter 41877; the support agent typed the new meter as 418777.
UPDATE wallets SET balance_paise = balance_paise - 80000 WHERE meter_id = 2210;
UPDATE wallets SET balance_paise = balance_paise + 80000 WHERE meter_id = 418777;
