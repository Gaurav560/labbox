#!/usr/bin/env bash
# Used only by `labbox test-lab`: what the learner runs in chapter 19.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -q -o /dev/null -f roles.sql
# \password asks at the terminal. setsid takes the terminal away, so that psql reads the answers from here.
printf 'labpass\nlabpass\n' | setsid -w psql -v ON_ERROR_STOP=1 -q -c '\password auditor' > /dev/null 2>&1
psql -v ON_ERROR_STOP=1 -q -o /dev/null -f rls.sql
