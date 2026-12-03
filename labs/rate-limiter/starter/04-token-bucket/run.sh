#!/usr/bin/env bash
# Starts Pinpoint on port 8001: one server. Run it again after every change.
cd "$(dirname "$0")"
pkill -u "$(id -u)" -f "uvicorn app:app" 2>/dev/null
sleep 0.5
PORT=8001 nohup uvicorn app:app --host 0.0.0.0 --port 8001 --no-access-log > /tmp/pinpoint-8001.log 2>&1 &
for _ in $(seq 1 40); do
  curl -s -o /dev/null localhost:8001/health && break
  sleep 0.3
done
echo "Pinpoint is running on port 8001 (errors go to /tmp/pinpoint-8001.log). Try:"
echo '  curl -s -H "X-API-Key: demo" localhost:8001/pin/411001'
