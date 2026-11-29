-- Chapter 17: the support tool's log, and permission for replication connections from the lab network (pg_hba.conf
-- is chapter 19; here the setup adds the one line pg_basebackup and pg_receivewal need, once).
SET client_min_messages TO warning;
CREATE TABLE support_log (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  at            timestamptz NOT NULL DEFAULT clock_timestamp(),
  action        text        NOT NULL,
  wallets       bigint,
  wallets_total bigint
);
COPY (SELECT 'host replication all all scram-sha-256')
  TO PROGRAM 'grep -q "^host replication all all scram-sha-256" "$PGDATA/pg_hba.conf" || cat >> "$PGDATA/pg_hba.conf"';
SELECT pg_reload_conf();
