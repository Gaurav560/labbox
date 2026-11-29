#!/usr/bin/env bash
# Used only by `labbox test-lab`: chapter 18's replica, started and given hot_standby_feedback.
set -euo pipefail
pg_basebackup -D replica -R -X stream -c fast -C -S reports_replica
pg_ctl -D replica -o "-p 5433 -c unix_socket_directories=/tmp" -l replica.log -w start
PGHOST=127.0.0.1 PGPORT=5433 psql -q -c "ALTER SYSTEM SET hot_standby_feedback = on" -c "SELECT pg_reload_conf()" > /dev/null
