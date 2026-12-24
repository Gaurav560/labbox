-- operators (task operators_table): create the table operators, with an id, a whole number that the database
--   fills in (the primary key), and a name that must be given and must be unique. Then fill it with every operator
--   name that stands in buses, each name once.
-- Run it in the terminal, at the $ prompt:
--   cd /workspace/13-designing-tables && psql -f operators.sql

CREATE TABLE operators (
  id   integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL UNIQUE
);
INSERT INTO operators (name) SELECT DISTINCT operator FROM buses ORDER BY operator;
