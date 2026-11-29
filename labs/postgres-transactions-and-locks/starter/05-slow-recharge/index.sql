-- Chapter 5: make the recharge history page fast. Run it from this folder with:  psql -f index.sql

-- TODO (task add_index): create the index the history page needs: it finds a meter's recharges and wants them newest
--   first. On a live server, build it without blocking the recharges that keep arriving (CONCURRENTLY).
