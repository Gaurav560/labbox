-- Chapter 6: teach the planner that a feeder belongs to exactly one substation. Run it with:  psql -f stats.sql

-- A functional dependency: knowing the feeder tells you the substation.
CREATE STATISTICS meters_feeder_stats (dependencies) ON substation_id, feeder_id FROM meters;
-- Extended statistics are filled by ANALYZE, like the ordinary ones.
ANALYZE meters;
