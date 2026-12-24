-- Chapter 8: the low-balance page for Satara (circle 3) as ONE query. page.py uses it as soon as it holds a query.
-- Run it from this folder with:  psql -f low_balance.sql

-- TODO (task fix_n_plus_1): every Satara meter whose balance is under 5000 paise, with four columns:
--   serial, name, phone, balance_paise   in the order of the serial. One query for the whole page.
