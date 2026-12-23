#!/usr/bin/env bash
# Does, in the learner's 09-disk-full folder, the task that is done with a command. (The scripts of this chapter are beside this file.)
set -euo pipefail
truncate -s 0 server/var/log/app/debug.log
