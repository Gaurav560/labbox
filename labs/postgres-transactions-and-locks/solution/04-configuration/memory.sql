-- Chapter 4: give the monthly statement enough memory to sort in RAM. Run it with:  psql -f memory.sql

-- Both sorts fit with 16 MB (13310 kB and 12092 kB in memory); 32 MB leaves room for next month's growth.
-- Only for reports: work_mem is per sort, per connection, and the server has 100 connections and 1 GB of memory.
ALTER ROLE reports SET work_mem = '32MB';
