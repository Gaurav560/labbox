-- Chapter 19: an account for the regulator's auditor. Run it from this folder with:  psql -f roles.sql

-- pg_read_all_data: SELECT on every table, view and sequence, now and later. Nothing else.
CREATE ROLE auditor LOGIN PASSWORD 'labpass';
GRANT pg_read_all_data TO auditor;
