#!/usr/bin/env bash
# Used only by `labbox test-lab`: what the learner runs in chapter 9.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -q -o /dev/null -f partition.sql
psql -v ON_ERROR_STOP=1 -q -o /dev/null -f retention.sql
