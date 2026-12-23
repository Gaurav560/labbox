#!/usr/bin/env bash
# tidy.sh: works in a temporary file, and removes it again, however the script ends. It fails on purpose, to show that.
set -euo pipefail
work=$(mktemp)
trap 'rm -f "$work"; echo "removed $work"' EXIT
echo "working in $work"
cat no-such-report.txt > "$work"
echo "finished"
