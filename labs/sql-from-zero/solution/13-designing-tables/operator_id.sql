-- operator_id (task buses_operator_id): make every bus point at its operator. Give buses a column operator_id
--   that references operators, fill it in for every bus, then make it NOT NULL.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/13-designing-tables && psql -f operator_id.sql

ALTER TABLE buses ADD COLUMN operator_id integer REFERENCES operators(id);
UPDATE buses b SET operator_id = o.id FROM operators o WHERE o.name = b.operator;
ALTER TABLE buses ALTER COLUMN operator_id SET NOT NULL;
