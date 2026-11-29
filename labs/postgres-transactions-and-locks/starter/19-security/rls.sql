-- Chapter 19: each circle office sees only its own consumers. Run it from this folder with:  psql -f rls.sql
-- The office roles (circle_satara, circle_kolhapur) are members of circle_staff; staff_circles says which circle each
-- role belongs to.

-- TODO (task row_security): turn on row-level security for consumers, with a policy that lets circle_staff read only
--   the consumers of their own circle (current_user is the role name). Then make sure the recharge API and the auditor
--   still see every consumer.
