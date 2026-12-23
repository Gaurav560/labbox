#!/usr/bin/env bash
# For the tests only: removes the slow key and runs this chapter's finished app. A server that the lesson started itself (--reload) stays.
set -uo pipefail
redis-cli UNLINK analytics:raw
if [ -f /tmp/lab-app.pid ]; then
  kill "$(cat /tmp/lab-app.pid)"
  rm /tmp/lab-app.pid
  sleep 1
fi
curl -s -o /dev/null localhost:8000/docs && exit 0
setsid nohup uvicorn app:app --host 0.0.0.0 --port 8000 > /tmp/lab-app.log 2>&1 < /dev/null &
echo $! > /tmp/lab-app.pid
for _ in $(seq 1 150); do
  curl -s -o /dev/null localhost:8000/docs && exit 0
  sleep 0.2
done
cat /tmp/lab-app.log
exit 1
