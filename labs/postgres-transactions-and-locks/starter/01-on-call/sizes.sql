-- Chapter 1: how big is Gridpay? Run it from this folder with:  psql -f sizes.sql

-- TODO (task size_report): one row per table of Gridpay, the biggest first (by total size), with four columns:
--   table_name, table_size, indexes_size, total_size
--   Make the sizes readable with pg_size_pretty(...). The tables are the rows of pg_class with relkind = 'r' in the
--   public schema (relnamespace = 'public'::regnamespace).
