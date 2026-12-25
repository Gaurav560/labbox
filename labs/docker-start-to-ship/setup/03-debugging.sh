#!/bin/sh
# Chapter 3 setup: plant two broken copies of the board for the learner to debug. By hand (bash
# /lab/setup/03-debugging.sh) it always removes both and plants them again. The platform runs it with "after-break" at every
# start of the machine, because containers stop when the machine does: a board that the learner has fixed already is then
# only started again, never replaced by a broken one.
set -e
cd /workspace/03-debugging
fixed() {  # $1 = container, $2 = what a planted one has in its command or settings
  config=$(docker inspect -f "{{json .Config}}" "$1" 2>/dev/null) && ! printf "%s" "$config" | grep -q -- "$2"  # a missing one is not fixed
}
docker pull -q python:3.15-slim >/dev/null
# 1: a typo in the command. The container starts, its shell cannot find the program, and it exits.
if [ "${1:-}" = after-break ] && fixed board-broken-1 "pyhton"; then docker start board-broken-1 >/dev/null || true; else
  docker rm -f board-broken-1 >/dev/null 2>&1 || true
  docker run -d --name board-broken-1 -p 8081:8080 -v /workspace/03-debugging:/app -w /app python:3.15-slim \
    sh -c "pyhton board.py" >/dev/null
fi
# 2: runs fine, but listens only on 127.0.0.1 inside its own network namespace.
if [ "${1:-}" = after-break ] && fixed board-broken-2 "BIND=127.0.0.1"; then docker start board-broken-2 >/dev/null || true; else
  docker rm -f board-broken-2 >/dev/null 2>&1 || true
  docker run -d --name board-broken-2 -p 8082:8080 -e BIND=127.0.0.1 -v /workspace/03-debugging:/app -w /app \
    python:3.15-slim python board.py >/dev/null
fi
echo "Planted board-broken-1 and board-broken-2."
