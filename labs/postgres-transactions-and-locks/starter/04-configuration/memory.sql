-- Chapter 4: give the monthly statement enough memory to sort in RAM. Run it with:  psql -f memory.sql

-- TODO (task work_mem_fix): the statement's two sorts spill to disk with work_mem = 4MB. Give the reports role, and
--   only that role, a work_mem big enough for both sorts to stay in memory (look at the plan with more memory first:
--   SET work_mem = '...'; in your own session, then run statement.sql's query).
