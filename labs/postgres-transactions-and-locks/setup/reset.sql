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
-- What was set for the role postgres, or for all roles, belongs to no database and would outlive this one: an idle timeout of a minute from
-- chapter 12 would end the forgotten sessions of chapters 14 and 20 before the learner has seen them.
ALTER ROLE postgres RESET ALL;
ALTER ROLE ALL RESET ALL;
CREATE DATABASE gridpay;
