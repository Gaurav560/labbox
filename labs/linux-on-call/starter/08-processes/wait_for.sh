#!/usr/bin/env bash
# wait_for.sh FILE: wait until FILE exists, but never longer than 3 seconds.
# An example to read and run (chapter 8, "Waiting, but not for ever"). Nothing to change here.
file="$1"
for try in 1 2 3 4 5 6; do
  if ls "$file" > /dev/null 2>&1; then
    echo "try $try: $file is there"
    exit 0
  fi
  echo "try $try: not yet"
  sleep 0.5
done
echo "gave up after 3 seconds"
exit 1
