-- Chapter 6: teach the planner that a feeder belongs to exactly one substation. Run it with:  psql -f stats.sql

-- TODO (task fix_estimate): create extended statistics on meters for the two columns that go together, fill them,
--   and run outage.sql again: the estimate should be close to the 250 meters that are really on feeder 41.
