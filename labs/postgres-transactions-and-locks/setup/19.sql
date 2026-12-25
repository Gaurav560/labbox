-- Chapter 19: the recharge API's role, and the circle offices: a group role circle_staff, one login role per office,
-- and a table saying which circle each office's role belongs to.
SET client_min_messages TO warning;
CREATE EXTENSION pg_stat_statements;  -- the lesson looks for a password in the statistics
SELECT pg_stat_statements_reset();    -- and an earlier visit to this chapter may have left one there
CREATE ROLE recharge_api LOGIN PASSWORD 'labpass';
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO recharge_api;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO recharge_api;
CREATE ROLE circle_staff NOLOGIN;
CREATE ROLE circle_satara LOGIN PASSWORD 'labpass' IN ROLE circle_staff;
CREATE ROLE circle_kolhapur LOGIN PASSWORD 'labpass' IN ROLE circle_staff;
CREATE TABLE staff_circles (
  role_name text PRIMARY KEY,
  circle_id smallint NOT NULL REFERENCES circles(id)
);
INSERT INTO staff_circles VALUES ('circle_satara', 3), ('circle_kolhapur', 4);
GRANT SELECT ON consumers, meters, wallets, circles, staff_circles TO circle_staff;
