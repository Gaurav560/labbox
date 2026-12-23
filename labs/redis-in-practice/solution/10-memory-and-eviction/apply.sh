#!/usr/bin/env bash
# For the tests only: chapter 14's tasks, done the way the chapter teaches.
set -euo pipefail
redis-cli UNLINK debug:log
redis-cli CONFIG SET maxmemory-policy volatile-lru
