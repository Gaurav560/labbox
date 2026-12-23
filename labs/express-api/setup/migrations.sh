#!/usr/bin/env bash
# Chapter 13 setup: an empty hivelog database (no tables at all), so the migrations build it from nothing.
set -euo pipefail
export PGHOST=db PGUSER=postgres PGPASSWORD=labpass
for i in $(seq 1 30); do pg_isready -q -h db && break; sleep 1; done
psql -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = 'hivelog'" | grep -q 1 || psql -d postgres -qc "CREATE DATABASE hivelog"
psql -d postgres -qc "ALTER DATABASE hivelog ALLOW_CONNECTIONS true" # chapter 20 closes the database for a moment
psql -d hivelog -q -v ON_ERROR_STOP=1 -c "SET client_min_messages TO warning" -c "DROP SCHEMA public CASCADE" -c "CREATE SCHEMA public" > /dev/null
