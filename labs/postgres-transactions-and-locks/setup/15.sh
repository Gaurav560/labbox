#!/usr/bin/env bash
# Chapter 15: the report tool was set to a pool of 70 connections, the recharge API holds its usual 20. With 100
# allowed and 3 kept for superusers, a new recharge API instance cannot connect.
set -euo pipefail
setsid python3 /lab/setup/sessions.py "report-tool@reports:70" "recharge-api@recharge_api:20" \
  > /tmp/gridpay-bg/15.log 2>&1 < /dev/null &
echo $! > /tmp/gridpay-bg/15.pid
for _ in $(seq 1 100); do
  n=$(psql -d gridpay -tAc "SELECT count(*) FROM pg_stat_activity WHERE application_name IN ('report-tool', 'recharge-api')")
  [ "$n" = "90" ] && exit 0
  sleep 0.2
done
echo "the background sessions did not start" >&2
exit 1
