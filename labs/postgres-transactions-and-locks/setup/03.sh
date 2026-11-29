#!/usr/bin/env bash
# Chapter 3: tonight's work so far, run as the applications' own roles, so pg_stat_statements has a story to tell.
set -euo pipefail
cat > /tmp/gridpay-bg/recharge.sql <<'SQL'
\set m random(1, 50000)
INSERT INTO recharges (meter_id, amount_paise, channel, status, created_at) VALUES (:m, 50000, 'upi', 'success', now());
SQL
psql -d gridpay -qc "SELECT pg_stat_statements_reset()" > /dev/null
PGUSER=recharge_api PGPASSWORD=labpass PGAPPNAME=recharge-api pgbench -n -t 2000 -c 1 -f /tmp/gridpay-bg/recharge.sql gridpay > /dev/null 2>&1
for b in $(seq 0 199); do
  echo "INSERT INTO readings SELECT 1 + ($b * 250 + g) % 50000, timestamptz '2026-11-28 23:00+05:30', 0.150 + (g % 7) * 0.05 FROM generate_series(1, 250) AS g;"
done | PGUSER=meter_feed PGPASSWORD=labpass PGAPPNAME=meter-feed psql -d gridpay -q > /dev/null
psql -d gridpay -qc "CHECKPOINT" > /dev/null
PGUSER=billing PGPASSWORD=labpass PGAPPNAME=fixed-charge psql -d gridpay -qc \
  "UPDATE wallets SET balance_paise = balance_paise - 1500, updated_at = '2026-11-28 23:30+05:30'" > /dev/null
