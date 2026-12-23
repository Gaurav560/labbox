#!/usr/bin/env bash
# Starts Pinpoint on port 8001: one server. Run it again after every change.
cd "$(dirname "$0")"

# Stop the app that is running, this chapter's or another one's, and wait until it has ended.
pkill -u "$(id -u)" -f "uvicorn app:app"
for _ in $(seq 1 50); do
  pgrep -u "$(id -u)" -f "uvicorn app:app" > /dev/null || break
  sleep 0.1
done
pkill -9 -u "$(id -u)" -f "uvicorn app:app"

# The log is kept in this chapter's folder, where Check can read it too. /tmp/pinpoint-8001.log leads to it.
log=/tmp/pinpoint-8001.log
rm -f "$log"
mkdir -p __pycache__ && : > __pycache__/pinpoint-8001.log && ln -s "$PWD/__pycache__/pinpoint-8001.log" "$log"

PORT=8001 nohup uvicorn app:app --host 0.0.0.0 --port 8001 --no-access-log > "$log" 2>&1 &
app=$!

# Wait until it answers. An app with a mistake in its code ends by itself: then there is nothing to wait for.
for _ in $(seq 1 100); do
  curl -sf -o /dev/null localhost:8001/health && answers=yes && break
  kill -0 "$app" 2> /dev/null || break
  sleep 0.3
done

if [ "$answers" != yes ]; then
  if kill -0 "$app" 2> /dev/null; then
    echo "Pinpoint has been starting for half a minute and does not answer yet. Something in your code does not come to an end,"
    echo "perhaps a loop. The app runs the whole file when it starts, also a line at the bottom that only tries your function."
    kill "$app"
    echo "No answer within half a minute, stopped by run.sh" >> "$log"
  elif ! grep -qE "^Traceback|ERROR" "$log"; then
    echo "Pinpoint started and then ended by itself, without an error. Is there an exit() or a quit() in your code?"
  else
    echo "Pinpoint did not start. Its log, $log, says why:"
    echo
    # Of a long Python error, only the lines about your own files, and the error itself.
    why=$(awk '/^Traceback/ { own = ""; ours = 0; inside = 1; next }
               inside && /^ / { if (/^  File /) ours = /"\/workspace\//; if (ours) own = own $0 "\n"; next }
               inside && /./ { error = $0; inside = 0 }
               END { printf "%s%s", own, error }' "$log")
    if [ -n "$why" ]; then echo "$why"; else tail -n 5 "$log"; fi
  fi
  echo
  echo "Correct the mistake, or remove the line if it only tried something. Save the file, then run this again: bash run.sh"
  exit 1
fi
echo "Pinpoint is running on port 8001 (errors go to $log). Try:"
echo '  curl -s -H "X-API-Key: demo" localhost:8001/pin/411001'
