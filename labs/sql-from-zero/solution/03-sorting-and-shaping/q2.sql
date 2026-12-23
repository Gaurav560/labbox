-- q2 (task distinct_operators): list every bus operator's name exactly once, from A to Z.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/03-sorting-and-shaping && psql -f q2.sql

SELECT DISTINCT operator
FROM buses
ORDER BY operator;
