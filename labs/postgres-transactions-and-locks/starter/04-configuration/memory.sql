-- Chapter 4: give the monthly statement enough memory to sort in RAM. Run it with:  psql -f memory.sql

-- TODO (task work_mem_fix): the statement's two sorts spill to disk with 4 MB of work_mem. Every new session of the
--   reports role, and of no other role, must get enough for both sorts to stay in memory, with some room for next
--   month. Find the number first, on one connection (the lesson shows how).
