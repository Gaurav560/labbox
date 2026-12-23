#!/usr/bin/env bash
# Chapter 1 setup: two folders that Git does not know yet. practice holds a packing list, to try things in; trails
# holds the Trails website's first two files. The learner makes both repositories.
set -euo pipefail
source /lab/setup/common.sh
fresh 01-why-version-control
mkdir practice trails
cat > practice/packing-list.md <<'MD'
# Packing list

- Torch
- Raincoat
- Whistle
MD
cd trails
trails_v1
ready 01-why-version-control
