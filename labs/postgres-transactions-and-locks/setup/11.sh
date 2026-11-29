#!/usr/bin/env bash
# Chapter 11: load today's two functions.
set -euo pipefail
psql -d gridpay -v ON_ERROR_STOP=1 -q -f /lab/setup/11-functions.sql > /dev/null
