-- Chapter 2: look inside Gridpay's tables. Run it from this folder with:  psql -f look.sql
-- (pageinspect, the extension that reads raw pages, is already installed in gridpay.)

-- Where each circle row lives: (page, position on the page).
SELECT ctid, id, name FROM circles;

-- The page header of circles' only page, then the rows on it, as Postgres stores them.
SELECT lower, upper, pagesize FROM page_header(get_raw_page('circles', 0));
SELECT lp, lp_off, lp_len, t_xmin, t_xmax, t_ctid, t_hoff FROM heap_page_items(get_raw_page('circles', 0));

-- The hidden columns of a wallet.
SELECT ctid, xmin, xmax, meter_id, balance_paise FROM wallets WHERE meter_id = 4242;
