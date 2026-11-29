-- Chapter 4: the reports role runs the monthly statement; a teammate tuned two settings with ALTER SYSTEM last month.
SET client_min_messages TO warning;
CREATE ROLE reports LOGIN PASSWORD 'labpass';
GRANT SELECT ON ALL TABLES IN SCHEMA public TO reports;
ALTER SYSTEM SET random_page_cost = 1.1;
ALTER SYSTEM SET log_temp_files = 0;
SELECT pg_reload_conf();
