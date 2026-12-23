#!/usr/bin/env bash
# For the tests only: chapter 5's tasks, done the way the chapter teaches.
set -euo pipefail
redis-cli DEL visitors:today sales:today
redis-cli SADD visitors:today asha ravi asha meera ravi
redis-cli SINTERSTORE customers:both customers:kothrud customers:baner
redis-cli ZADD sales:today 120 mangoes 80 rice 45 dal
redis-cli ZINCRBY sales:today 5 dal
