-- Chapter 19: an account for the regulator's auditor. Run it from this folder with:  psql -f roles.sql

-- The password is not here: psql -c '\password auditor' asks for it and sends only its SCRAM verifier.
CREATE ROLE auditor LOGIN;
-- pg_read_all_data: SELECT on every table, view and sequence, now and later. Nothing else.
GRANT pg_read_all_data TO auditor;
