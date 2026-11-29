#!/usr/bin/env bash
# Chapter 13: load settle() as it is today, then let two settlement workers cross on the same pair of wallets, as they
# did at month end. One of them dies in a deadlock, and the server log keeps the report.
set -euo pipefail
psql -d gridpay -v ON_ERROR_STOP=1 -q -f /lab/setup/13-settle.sql > /dev/null
PGAPPNAME=settlement-1 psql -d gridpay -qc "SELECT settle(1207, 3388, 25000)" > /dev/null 2>&1 &
PGAPPNAME=settlement-2 psql -d gridpay -qc "SELECT settle(3388, 1207, 18000)" > /dev/null 2>&1 &
wait || true
exit 0
