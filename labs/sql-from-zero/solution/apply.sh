#!/usr/bin/env bash
# Used only by `labbox test-lab`: run every script that changes the database, in chapter order. The query files
# (q1.sql, q2.sql) are checked as they are.
set -euo pipefail
cd /workspace
files=(09-tables-and-constraints/reviews.sql 09-tables-and-constraints/one_seat.sql
       10-changing-data/add_trip.sql 10-changing-data/raise_fares.sql
       11-transactions/move_booking.sql 11-transactions/refund_trip.sql)
# The searches table is there only when chapter 12 was opened (test-lab can be asked for some chapters only).
if [ "$(psql -tAc "SELECT to_regclass('searches') IS NOT NULL")" = t ]; then
  files+=(12-indexes/passenger_index.sql 12-indexes/trip_search_index.sql 12-indexes/weekend_index.sql)
fi
files+=(13-designing-tables/operators.sql 13-designing-tables/operator_id.sql)
for f in "${files[@]}"; do
  psql -q -v ON_ERROR_STOP=1 -f "$f" > /dev/null
done
