#!/usr/bin/env bash
# Restart the dev backend (4 workers) so it loads new lab content. Keeps SIGNUPS_PER_IP_HOUR, IDE_ORIGIN and
# CORS_ORIGINS from the running one; set any of them when calling this script to change it (IDE_ORIGIN= turns it off).
# A single stop signal waits for open terminals and websockets, sometimes for minutes; a second one forces it.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOG="${1:-/tmp/labbox-backend.log}"
# the dev uvicorn main process: "<venv>/python3.12 <venv>/uvicorn app.main:app --port 8000 ...". Only port 8000 and
# never /srv/labbox/prod: the live site's backend (port 8100) runs the same command on this laptop.
main_pid() { ps -eo pid=,args= | awk '$2 ~ /python/ && $3 ~ /uvicorn$/ && $4 == "app.main:app" && / --port 8000( |$)/ && $3 !~ /^\/srv\/labbox\/prod/ {print $1; exit}'; }
M=$(main_pid)
V=""
KEEP=()
if [ -n "${M:-}" ]; then
  V=$(tr '\0' '\n' < "/proc/$M/environ" | grep "^SIGNUPS_PER_IP_HOUR=" | cut -d= -f2)
  for k in IDE_ORIGIN CORS_ORIGINS; do
    [ -z "${!k+x}" ] && KEEP+=("$(tr '\0' '\n' < "/proc/$M/environ" | grep "^$k=" || true)")
  done
  kill -INT "$M"; sleep 1; kill -INT "$M" 2>/dev/null
  for _ in $(seq 1 60); do ss -ltn | grep -q ':8000 ' || break; sleep 0.5; done
fi
for kv in "${KEEP[@]}"; do [ -n "$kv" ] && export "${kv?}"; done
cd "$ROOT/backend" && SIGNUPS_PER_IP_HOUR="${SIGNUPS_PER_IP_HOUR:-${V:-60}}" nohup .venv/bin/uvicorn app.main:app --port 8000 --workers 4 > "$LOG" 2>&1 &
for _ in $(seq 1 60); do curl -s -o /dev/null localhost:8000/api/catalog && break; sleep 0.5; done
NEW=$(main_pid)
echo "backend pid $NEW, started $(ps -o lstart= -p "$NEW")"
