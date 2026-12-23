#!/usr/bin/env bash
# For the tests only: chapter 13's tasks, done the way the chapter teaches.
set -euo pipefail
redis-cli SET answer:slow_key report:2025
redis-cli SET answer:slow_command ZRANGE
redis-cli CONFIG SET slowlog-log-slower-than 10000
redis-cli CONFIG SET slowlog-max-len 1000
