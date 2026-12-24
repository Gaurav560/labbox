-- Chapter 19: who sees what? Run it from this folder with:  psql -f whoami.sql
SET ROLE circle_satara;   SELECT current_user, count(*) FROM consumers;
SET ROLE circle_kolhapur; SELECT current_user, count(*) FROM consumers;
SET ROLE recharge_api;    SELECT current_user, count(*) FROM consumers;
SET ROLE auditor;         SELECT current_user, count(*) FROM consumers;
RESET ROLE;               SELECT current_user, count(*) FROM consumers;
