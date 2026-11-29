-- Chapter 2: how many pages do recharges and meters fill, and how many rows fit on a page?
-- Run it from this folder with:  psql -f pages.sql

-- TODO (task page_count): two rows, one for recharges and one for meters, with four columns:
--   table_name, pages, rows, rows_per_page
--   pages: the table's size in bytes divided by the page size (8192); rows: the real number of rows, counted now;
--   rows_per_page: rows divided by pages, rounded to one decimal.
