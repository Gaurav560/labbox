#!/usr/bin/env bash
# The setup of every chapter (lab.yaml), so that each one works when it is the first one opened, and after Reset lab.
# It fills Safar's database only when one of the six tables is missing or empty, so it never takes back what a learner
# changed. The tables themselves are in restore.sql, the same file that every learner has in /workspace.
set -euo pipefail
# The database safar is made with the service. Somebody who tried DROP DATABASE has none: make it again.
if ! psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'safar'" | grep -q 1; then
  psql -d postgres -q -c "CREATE DATABASE safar"
fi
ready=$(PGOPTIONS='-c lock_timeout=5s' psql -d safar -tAc "SELECT EXISTS (TABLE cities) AND EXISTS (TABLE routes)
  AND EXISTS (TABLE buses) AND EXISTS (TABLE trips) AND EXISTS (TABLE passengers) AND EXISTS (TABLE bookings)" 2>&1) || true
case "$ready" in
  t) ;;                 # all six are there and hold rows
  *"lock timeout"*) ;;  # they are there: a transaction of the learner's is open and holds one of them
  *) psql -d safar -f /lab/setup/restore.sql ;;
esac
