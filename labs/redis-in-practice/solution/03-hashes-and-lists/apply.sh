#!/usr/bin/env bash
# For the tests only: chapter 4's tasks, done the way the chapter teaches.
set -euo pipefail
redis-cli DEL catalogue customer:42 orders:pending
redis-cli HSET catalogue rice 60 dal 120 mangoes 300
redis-cli HSET customer:42 name Asha orders 7
redis-cli HINCRBY customer:42 orders 1
redis-cli HSET customer:42 tier gold
redis-cli LPUSH orders:pending o1 o2 o3
redis-cli RPOP orders:pending
