#!/usr/bin/env bash
# Does, in the learner's 07-permissions folder, the two tasks that are done with commands.
set -euo pipefail
chmod 755 hello.sh
chmod 600 keys/deploy-key.pem
chmod 700 keys
