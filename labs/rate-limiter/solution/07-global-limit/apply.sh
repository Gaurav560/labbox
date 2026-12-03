#!/usr/bin/env bash
# Used only by `labbox test-lab`: start this chapter's solution, as a learner would with run.sh.
set -euo pipefail
cd "$(dirname "$0")"
setsid bash run.sh > /tmp/run.log 2>&1 < /dev/null
