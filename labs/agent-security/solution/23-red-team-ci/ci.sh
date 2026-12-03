#!/usr/bin/env bash
# What CI runs on every pull request: the unit checks, then the red-team gate. A non-zero exit fails the build.
set -e
cd "$(dirname "$0")"
python3 suite.py > /dev/null
python3 gate.py --sometimes
