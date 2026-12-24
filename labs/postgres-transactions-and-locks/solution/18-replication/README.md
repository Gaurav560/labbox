# Chapter 18: a replica for the reports

The replica, with its slot:

    pg_basebackup -D /tmp/replica -R -X stream -c fast -C -S reports_replica
    pg_ctl -D /tmp/replica -o "-p 5433 -c unix_socket_directories=/tmp" -l replica.log -w start
    PGHOST=127.0.0.1 PGPORT=5433 psql -c "SELECT pg_is_in_recovery()"

The feedback, on the replica, and its effect on the primary:

    PGHOST=127.0.0.1 PGPORT=5433 psql -c "ALTER SYSTEM SET hot_standby_feedback = on" -c "SELECT pg_reload_conf()"
    PGHOST=127.0.0.1 PGPORT=5433 psql -c "SHOW hot_standby_feedback"
    psql -c "SELECT slot_name, active, xmin FROM pg_replication_slots"
