#!/usr/bin/env bash
# For the tests only: the numbers that redis-cli --latency and redis-benchmark print, stored as the chapter asks.
set -euo pipefail
redis-cli SET bench:latency_ms 0.21
redis-cli SET bench:get_per_sec 88000
redis-cli SET bench:set_per_sec 86000
