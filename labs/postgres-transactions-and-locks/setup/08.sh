#!/usr/bin/env bash
# Chapter 8: a working day in a few seconds, so pg_stat_statements has something to say.
set -euo pipefail
psql -d gridpay -qc "SELECT pg_stat_statements_reset()" > /dev/null
cat > /tmp/gridpay-bg/history.sql <<'SQL'
\set m random(1, 50000)
SELECT id, amount_paise, channel, status, created_at FROM recharges WHERE meter_id = :m ORDER BY created_at DESC LIMIT 20;
SQL
PGAPPNAME=recharge-api pgbench -n -t 20000 -c 1 -f /tmp/gridpay-bg/history.sql gridpay > /dev/null 2>&1
mkdir -p /tmp/gridpay-bg/page && cp /lab/setup/08-page.py /tmp/gridpay-bg/page/page.py && : > /tmp/gridpay-bg/page/low_balance.sql
for _ in 1 2 3 4 5; do python3 /tmp/gridpay-bg/page/page.py > /dev/null; done
PGUSER=reports PGPASSWORD=labpass PGAPPNAME=monthly-statement psql -d gridpay -q -o /dev/null -c "
SELECT m.serial, r.created_at, r.amount_paise,
       sum(r.amount_paise) OVER (PARTITION BY r.meter_id ORDER BY r.created_at) AS running_total
FROM recharges r JOIN meters m ON m.id = r.meter_id
WHERE r.created_at >= '2026-11-01' AND r.created_at < '2026-12-01' AND r.status = 'success'
ORDER BY m.serial, r.created_at"
