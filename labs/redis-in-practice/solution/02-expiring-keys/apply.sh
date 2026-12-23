#!/usr/bin/env bash
# For the tests only: chapter 3's tasks, done the way the chapter teaches.
set -euo pipefail
redis-cli SET otp:9876543210 4821 EX 300
redis-cli EXPIRE session:7f3a 1800
redis-cli PERSIST promo:diwali
