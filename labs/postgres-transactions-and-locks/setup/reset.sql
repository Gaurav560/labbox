-- Run by chapter.sh on the postgres database: removes everything a chapter may have added to the server.
SET client_min_messages TO warning;
SELECT pg_terminate_backend(pid) FROM pg_stat_activity
 WHERE pid <> pg_backend_pid() AND backend_type = 'client backend' AND datname IS DISTINCT FROM 'postgres';
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE backend_type = 'walsender';
SELECT pg_sleep(0.3);
SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots WHERE NOT active;
SELECT format('DROP DATABASE %I WITH (FORCE)', datname) FROM pg_database WHERE datname LIKE 'gridpay%' \gexec
SELECT format('DROP ROLE %I', rolname) FROM pg_roles WHERE rolname NOT LIKE 'pg\_%' AND rolname <> 'postgres' \gexec
ALTER SYSTEM RESET ALL;
SELECT pg_reload_conf();
CREATE DATABASE gridpay;
