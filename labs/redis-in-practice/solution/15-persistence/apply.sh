#!/usr/bin/env bash
# For the tests only: chapter 15's tasks, done the way the chapter teaches.
set -euo pipefail
redis-cli CONFIG SET appendonly yes
redis-cli CONFIG SET appendfsync everysec
redis-cli CONFIG SET save "3600 1 300 100 60 10000"
for _ in $(seq 1 100); do  # switching the log on starts a background write of its own: BGSAVE waits for it
  redis-cli INFO persistence | grep -q "aof_rewrite_in_progress:0" && break
  sleep 0.2
done
redis-cli BGSAVE
# restore_cart: last night's backup in a small server of our own, and only the one key goes over
mkdir -p /tmp/lastnight && cp /workspace/15-persistence/backup.rdb /tmp/lastnight/
redis-server --port 7001 --bind 127.0.0.1 --dir /tmp/lastnight --dbfilename backup.rdb --save "" --daemonize yes --logfile restore.log
for _ in $(seq 1 50); do redis-cli -h localhost -p 7001 PING 2> /dev/null | grep -q PONG && break; sleep 0.2; done
redis-cli -h localhost -p 7001 MIGRATE redis 6379 cart:58 0 5000 COPY
redis-cli -h localhost -p 7001 SHUTDOWN NOSAVE || true
