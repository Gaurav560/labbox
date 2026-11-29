#!/usr/bin/env bash
# Chapter 12: the lock queue. An analyst's session opened a transaction, read wallets, and was forgotten (idle in
# transaction). A migration then asked for wallets to add a column and waits behind it; every recharge now waits
# behind the migration. The sessions run as root, so the learner cannot simply kill the processes.
set -euo pipefail
psql -d gridpay -qc "ALTER DATABASE gridpay RESET idle_in_transaction_session_timeout" > /dev/null
PGAPPNAME=tariff-analysis setsid nohup bash -c \
  '(echo "BEGIN; SELECT tariff, count(*), sum(balance_paise) FROM wallets JOIN meters ON meters.id = wallets.meter_id GROUP BY tariff;"; sleep 86400) | psql -d gridpay -q' \
  > /dev/null 2>&1 < /dev/null &
echo $! > /tmp/gridpay-bg/12-analysis.pid
for _ in $(seq 1 50); do
  n=$(psql -d gridpay -tAc "SELECT count(*) FROM pg_stat_activity WHERE application_name = 'tariff-analysis' AND state = 'idle in transaction'")
  [ "$n" = "1" ] && break
  sleep 0.2
done
PGAPPNAME=migration setsid nohup psql -d gridpay -qc \
  "ALTER TABLE wallets ADD COLUMN low_balance_alert boolean NOT NULL DEFAULT false" > /dev/null 2>&1 < /dev/null &
echo $! > /tmp/gridpay-bg/12-migration.pid
sleep 0.5
setsid python3 /lab/setup/sessions.py \
  "recharge-api:3:UPDATE wallets SET balance_paise = balance_paise + 50000, updated_at = now() WHERE meter_id = 4242" \
  > /tmp/gridpay-bg/12.log 2>&1 < /dev/null &
echo $! > /tmp/gridpay-bg/12.pid
for _ in $(seq 1 50); do
  n=$(psql -d gridpay -tAc "SELECT count(*) FROM pg_stat_activity WHERE application_name = 'recharge-api' AND wait_event_type = 'Lock'")
  [ "$n" = "3" ] && exit 0
  sleep 0.2
done
echo "the recharge sessions did not start waiting" >&2
exit 1
