-- Chapter 18: replication connections from the lab network (as in chapter 17), and the reports role.
SET client_min_messages TO warning;
COPY (SELECT 'host replication all all scram-sha-256')
  TO PROGRAM 'line=$(cat); grep -q "^$line" "$PGDATA/pg_hba.conf" || echo "$line" >> "$PGDATA/pg_hba.conf"';
SELECT pg_reload_conf();
CREATE ROLE reports LOGIN PASSWORD 'labpass';
GRANT SELECT ON ALL TABLES IN SCHEMA public TO reports;
