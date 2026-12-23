#!/usr/bin/env bash
# Does, in the learner's 13-networking folder, the task that is done with the running app. (The script of this chapter is beside this file.)
set -euo pipefail
app=
if ! curl -sf --max-time 3 -o /dev/null http://localhost:8080/health; then   # not running yet: start it here, and stop it at the end
  python3 server.py 8080 > /dev/null 2>&1 &
  app=$!
fi
for try in 1 2 3 4 5 6 7 8 9 10; do
  curl -sf http://localhost:8080/tonight > tonight-fetched.json && break
  sleep 0.5
done
if [ -n "$app" ]; then kill "$app"; fi
