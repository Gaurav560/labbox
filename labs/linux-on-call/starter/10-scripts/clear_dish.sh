#!/usr/bin/env bash
# clear_dish.sh: throws away one dish's old calibration. Run it like this: DISH=dish-2 bash clear_dish.sh
# (It only prints what it would delete, so you can safely try everything with it.)
set -euo pipefail
echo "would delete: calibration/$DISH"
