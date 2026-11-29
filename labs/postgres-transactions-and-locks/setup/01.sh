#!/usr/bin/env bash
# Chapter 1: a normal night's connections (the recharge API's pool, the meter feed, an admin) and the incident:
# the statement export, whose query has been running far too long. (Its slowness is made with pg_sleep, so it
# costs the lab no CPU; a real runaway would be burning one.)
set -euo pipefail
EXPORT="SELECT m.serial, sum(r.amount_paise) AS paid FROM recharges r JOIN meters m ON m.id = r.meter_id WHERE r.created_at >= '2026-11-01' AND pg_sleep(1) IS NOT NULL GROUP BY m.serial ORDER BY m.serial"
setsid python3 /lab/setup/sessions.py "recharge-api:6" "meter-feed:2" "statement-export:1:$EXPORT" \
  > /tmp/gridpay-bg/01.log 2>&1 < /dev/null &
echo $! > /tmp/gridpay-bg/01.pid
for _ in $(seq 1 50); do
  n=$(psql -d gridpay -tAc "SELECT count(*) FROM pg_stat_activity WHERE application_name = 'statement-export' AND state = 'active'")
  [ "$n" = "1" ] && exit 0
  sleep 0.2
done
echo "the export session did not start" >&2
exit 1
