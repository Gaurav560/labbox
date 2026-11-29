#!/usr/bin/env bash
# Chapter 14: a nightly export opened a REPEATABLE READ transaction and never finished: its snapshot is old, and
# VACUUM may not remove any row version that snapshot might still need. Then a week of wallet updates (every
# recharge, every fixed charge) leaves dead versions behind that nobody can clean.
set -euo pipefail
PGAPPNAME=nightly-export setsid nohup bash -c \
  '(echo "BEGIN ISOLATION LEVEL REPEATABLE READ; SELECT count(*) FROM consumers;"; sleep 86400) | psql -d gridpay -q' \
  > /dev/null 2>&1 < /dev/null &
echo $! > /tmp/gridpay-bg/14.pid
for _ in $(seq 1 50); do
  n=$(psql -d gridpay -tAc "SELECT count(*) FROM pg_stat_activity WHERE application_name = 'nightly-export' AND backend_xmin IS NOT NULL")
  [ "$n" = "1" ] && break
  sleep 0.2
done
for day in 1 2 3 4 5 6 7 8; do
  psql -d gridpay -qc "UPDATE wallets SET balance_paise = balance_paise + 1, updated_at = timestamptz '2026-11-20 06:00+05:30' + $day * interval '1 day'" > /dev/null
done
psql -d gridpay -qc "VACUUM wallets" > /dev/null
psql -d gridpay -qc "ANALYZE" > /dev/null
