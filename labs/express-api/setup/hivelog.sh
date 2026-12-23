#!/usr/bin/env bash
# Chapter setup (chapters 11 on): makes Hivelog's database as the chapter starts it. Running it again (Reset lab)
# puts every record back.
set -euo pipefail
export PGHOST=db PGUSER=postgres PGPASSWORD=labpass
for i in $(seq 1 30); do pg_isready -q -h db && break; sleep 1; done
psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'hivelog'" | grep -q 1 || psql -d postgres -qc "CREATE DATABASE hivelog"
psql -d postgres -qc "ALTER DATABASE hivelog ALLOW_CONNECTIONS true" # chapter 20 closes the database for a moment
psql -d hivelog -v ON_ERROR_STOP=1 -q -f /lab/setup/hivelog.sql > /dev/null
