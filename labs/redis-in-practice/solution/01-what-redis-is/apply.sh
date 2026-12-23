#!/usr/bin/env bash
# For the tests only: chapter 2's tasks, done the way the chapter teaches.
set -euo pipefail
redis-cli SET shop:name Basket
redis-cli SET shop:city Pune
redis-cli DEL orders:today
redis-cli INCR orders:today
redis-cli INCR orders:today
redis-cli INCR orders:today
redis-cli SET stock:eggs 120
redis-cli DECRBY stock:eggs 12
redis-cli DEL tmp:import:1 tmp:import:2 tmp:import:3 tmp:import:4 tmp:import:5
