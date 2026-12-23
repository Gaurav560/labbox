#!/usr/bin/env bash
# watchdog.sh: keep the Tara observatory app alive. cron runs it every minute.
#   http://localhost:8090/health answers with 200 within 3 seconds -> do nothing at all
#   otherwise (the app has stopped, or it is frozen) -> bring it back with app/start.sh, and once it answers again
#       add one line to watchdog.log: "YYYY-MM-DD HH:MM:SS restarted the app"
# It must work from any folder (cron does not start in this one).
cd /workspace/15-capstone
healthy() { curl -sf --max-time 3 -o /dev/null http://localhost:8090/health; }

if healthy; then
  exit 0
fi
pkill -KILL -f "[p]ython3 server.py"   # a frozen copy does not act on TERM, and it still holds the port
./app/start.sh > /dev/null
for try in 1 2 3 4 5; do
  sleep 1
  if healthy; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') restarted the app" >> watchdog.log
    exit 0
  fi
done
echo "the app does not come back: read app/logs/app.log" >&2
exit 1
