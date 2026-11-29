-- Chapter 6: the meters on feeder 41 (substation 5), for an outage notice. Estimate against reality.
-- Run it from this folder with:  psql -f outage.sql
EXPLAIN ANALYZE
SELECT * FROM meters WHERE substation_id = 5 AND feeder_id = 41;
