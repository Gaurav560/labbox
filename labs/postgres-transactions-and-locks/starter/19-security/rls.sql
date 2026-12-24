-- Chapter 19: each circle office sees only its own consumers. Run it from this folder with:  psql -f rls.sql
-- The office roles (circle_satara, circle_kolhapur) are members of circle_staff; staff_circles says which circle each
-- role belongs to.

-- TODO (task row_security): turn on row-level security for consumers. Each office reads only the consumers of its own
--   circle: one policy for their group circle_staff, with the help of staff_circles. The recharge API still reads, adds
--   and changes every consumer, and the auditor still reads every consumer.
