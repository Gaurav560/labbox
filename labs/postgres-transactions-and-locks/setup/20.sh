#!/usr/bin/env bash
# Chapter 20: 02:00. A support engineer opened a transaction at 01:40 to fix meter 4242's balance by hand, ran the
# UPDATE, and went home without committing: the row is locked. Recharges for 4242 wait behind it; and every History
# tab reads the whole recharges table.
set -euo pipefail
PGAPPNAME=psql-support setsid nohup bash -c \
  '(echo "BEGIN; UPDATE wallets SET balance_paise = balance_paise + 0 WHERE meter_id = 4242;"; sleep 86400) | psql -d gridpay -q' \
  > /dev/null 2>&1 < /dev/null &
echo $! > /tmp/gridpay-bg/20-support.pid
for _ in $(seq 1 50); do
  n=$(psql -d gridpay -tAc "SELECT count(*) FROM pg_stat_activity WHERE application_name = 'psql-support' AND state = 'idle in transaction'")
  [ "$n" = "1" ] && break
  sleep 0.2
done
setsid python3 /lab/setup/sessions.py \
  "recharge-api@recharge_api:2:UPDATE wallets SET balance_paise = balance_paise + 50000, updated_at = now() WHERE meter_id = 4242" \
  > /tmp/gridpay-bg/20.log 2>&1 < /dev/null &
echo $! > /tmp/gridpay-bg/20.pid
cat > /tmp/gridpay-bg/history.sql <<'SQL'
\set m random(1, 50000)
SELECT id, amount_paise, channel, status, created_at FROM recharges WHERE meter_id = :m ORDER BY created_at DESC LIMIT 20;
SQL
PGUSER=recharge_api PGPASSWORD=labpass PGAPPNAME=recharge-api pgbench -n -t 100 -c 2 -f /tmp/gridpay-bg/history.sql gridpay > /dev/null 2>&1
exit 0
