#!/usr/bin/env bash
# Chapter 21 setup: Hivelog's usual records (hivelog.sh), then two seasons of harvests.
set -euo pipefail
bash /lab/setup/hivelog.sh
export PGHOST=db PGUSER=postgres PGPASSWORD=labpass
psql -d hivelog -v ON_ERROR_STOP=1 -q -f /lab/setup/season.sql > /dev/null
