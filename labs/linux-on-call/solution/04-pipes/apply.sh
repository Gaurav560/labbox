#!/usr/bin/env bash
# Does, in the learner's 04-pipes folder, the two tasks that are done with commands.
set -euo pipefail
./build.sh > /dev/null 2> errors.txt || true  # the build fails, and that is the point
sort -u targets.txt > tonight-targets.txt
