#!/usr/bin/env bash
# Chapter setup (Reset lab runs it again): makes Gridpay's database as chapter $1 starts it, with $2 recharges
# (default 200,000). Runs as root in the workspace; the learner cannot read /lab, so the incidents stay a surprise.
set -euo pipefail
N="$1"
RECHARGES="${2:-200000}"
S=/lab/setup
export PGHOST=db PGUSER=postgres PGPASSWORD=labpass PGAPPNAME=labbox-setup
for _ in $(seq 1 60); do pg_isready -q -h db && break; sleep 1; done

# Stop the background sessions an earlier chapter started (each is a process group with a pid file).
mkdir -p /tmp/gridpay-bg
for f in /tmp/gridpay-bg/*.pid; do
  [ -e "$f" ] || continue
  kill -TERM -- "-$(cat "$f")" 2>/dev/null || true
  rm -f "$f"
done

# A clean server: no course databases, roles, slots or ALTER SYSTEM settings left from another chapter.
psql -d postgres -v ON_ERROR_STOP=1 -q -o /dev/null -f "$S/reset.sql"
psql -d gridpay -v ON_ERROR_STOP=1 -q -o /dev/null -f "$S/base.sql"
[ "$RECHARGES" = 0 ] || psql -d gridpay -v ON_ERROR_STOP=1 -q -o /dev/null -v n="$RECHARGES" -f "$S/recharges.sql"
[ -f "$S/$N.sql" ] && psql -d gridpay -v ON_ERROR_STOP=1 -q -o /dev/null -f "$S/$N.sql"
[ -f "$S/$N.sh" ] && bash "$S/$N.sh"
exit 0
