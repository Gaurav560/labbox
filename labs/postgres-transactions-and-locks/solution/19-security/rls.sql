-- Chapter 19: each circle office sees only its own consumers. Run it from this folder with:  psql -f rls.sql
-- The office roles (circle_satara, circle_kolhapur) are members of circle_staff; staff_circles says which circle each
-- role belongs to.

ALTER TABLE consumers ENABLE ROW LEVEL SECURITY;
-- Office staff: the consumers of their own circle.
CREATE POLICY own_circle ON consumers FOR SELECT TO circle_staff
  USING (circle_id = (SELECT circle_id FROM staff_circles WHERE role_name = current_user));
-- With row-level security on, a role without any policy sees no rows at all: the recharge API and the auditor need
-- their own.
CREATE POLICY api_all ON consumers TO recharge_api USING (true) WITH CHECK (true);
CREATE POLICY auditor_all ON consumers FOR SELECT TO auditor USING (true);
