#!/usr/bin/env bash
# Used only by `labbox test-lab`: what the learner runs in chapter 1.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -q -o /dev/null -f sessions.sql
