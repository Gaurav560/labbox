#!/usr/bin/env bash
# strict.sh: what happens after a command fails, in a script that starts with strict mode.
set -euo pipefail
echo "step 1"
false            # a command that does nothing except fail (exit code 1)
echo "step 2"
