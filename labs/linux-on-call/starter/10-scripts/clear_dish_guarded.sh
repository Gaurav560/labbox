#!/usr/bin/env bash
# clear_dish_guarded.sh: the same as clear_dish.sh, with one more line: a guard that refuses an empty DISH as well.
set -euo pipefail
: "${DISH:?DISH is not set. Run it like this: DISH=dish-2 bash clear_dish_guarded.sh}"
echo "would delete: calibration/$DISH"
