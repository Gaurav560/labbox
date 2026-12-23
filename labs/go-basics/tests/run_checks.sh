#!/usr/bin/env bash
# Check for Go from zero. LABBOX_CHAPTER (set by LabBox) names the chapter to check; without it every chapter runs.
#
#   driver/     the part every chapter shares: compile, ask go vet for remarks, run each task, explain what went wrong
#   kit/        what a task's check uses: Call, Pass, Fail, and the watch that stops endless loops
#   chapters/   one file for each task: chapters/<package>/<task id>.go
#
# Everything is built in a scratch module (/tmp/labbox) with a go.mod of our own. The learner's files are copied into it
# and never changed.
set -u
mkdir -p /tmp/labbox/check
printf 'module labbox/lab\n\ngo 1.27\n' > /tmp/labbox/go.mod
cp -r /check/tests/driver /check/tests/kit /tmp/labbox/check/
if ! (cd /tmp/labbox && go build -ldflags='-s -w' -o /tmp/labbox-check ./check/driver); then
  for task in $(echo "${LABBOX_TASKS:-}" | tr ',' ' '); do
    echo "@@RESULT {\"task\": \"$task\", \"passed\": false, \"message\": \"Check could not start. This is our mistake, not yours: press Check again, and tell us if it stays.\"}"
  done
  exit 1
fi
exec /tmp/labbox-check
