#!/usr/bin/env bash
# For the tests only: chapter 16's tasks, done the way the chapter teaches.
set -euo pipefail
redis-cli -h replica REPLICAOF redis 6379
redis-cli HSET "{customer:42}:cart" rice 2
redis-cli SADD "{customer:42}:wishlist" mangoes
