#!/usr/bin/env bash
# Does, in the learner's 06-finding folder, the two tasks that are done with commands.
set -euo pipefail
find server -type f -size +1M > big-files.txt
grep -rl 'DB_PASSWORD=' server > answer-secret.txt
