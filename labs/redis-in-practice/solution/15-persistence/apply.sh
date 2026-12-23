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
