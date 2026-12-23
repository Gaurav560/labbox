#!/usr/bin/env bash
# Does, in the learner's 03-reading-files folder, the two tasks that are done with commands.
set -euo pipefail
echo $(( $(wc -l < observations.csv) - 1 )) > answer-observations.txt
tail -n 20 app.log > recent.log
