#!/bin/sh
# Chapter 3 setup: plant two broken copies of the board for the learner to debug. Safe to run again by hand
# (bash /lab/setup/03-debugging.sh) if the machine was rebuilt: it replaces both.
set -e
cd /workspace/03-debugging
docker pull -q python:3.15-slim >/dev/null
docker rm -f board-broken-1 board-broken-2 >/dev/null 2>&1 || true
# 1: a typo in the command. The container starts, its shell cannot find the program, and it exits.
docker run -d --name board-broken-1 -p 8081:8080 -v /workspace/03-debugging:/app -w /app python:3.15-slim \
  sh -c "pyhton board.py" >/dev/null
# 2: runs fine, but listens only on 127.0.0.1 inside its own network namespace.
docker run -d --name board-broken-2 -p 8082:8080 -e BIND=127.0.0.1 -v /workspace/03-debugging:/app -w /app \
  python:3.15-slim python board.py >/dev/null
echo "Planted board-broken-1 and board-broken-2."
