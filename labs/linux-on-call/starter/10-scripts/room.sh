#!/usr/bin/env bash
# room.sh PERCENT: is there still room on the disk? An example to read and run (chapter 10). Nothing to change here.
if [ "$1" -ge 95 ]; then
  echo "nearly full: $1%" >&2
  exit 2
elif [ "$1" -ge 80 ]; then
  echo "filling up: $1%" >&2
  exit 1
else
  echo "enough room: $1%"
fi
