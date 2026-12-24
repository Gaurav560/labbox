#!/usr/bin/env bash
# Used only by `labbox test-lab`: chapter 18's replica, started and given hot_standby_feedback.
set -euo pipefail
# Port 5433 must be free: chapter 17's recovered server, if it still runs (as the README says).
if [ -d /tmp/restore ]; then pg_ctl -D /tmp/restore -m fast stop > /dev/null 2>&1 || true; fi
pg_basebackup -D /tmp/replica -R -X stream -c fast -C -S reports_replica
pg_ctl -D /tmp/replica -o "-p 5433 -c unix_socket_directories=/tmp" -l replica.log -w start
PGHOST=127.0.0.1 PGPORT=5433 psql -q -c "ALTER SYSTEM SET hot_standby_feedback = on" -c "SELECT pg_reload_conf()" > /dev/null
