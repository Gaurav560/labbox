#!/usr/bin/env bash
# One check per challenge; LABBOX_CHAPTER (set by LabBox) runs only that one.
cd /check/workspace
export PYTHONPATH=/check/tests  # common.py, which the checks share
if [ -n "${LABBOX_CHAPTER:-}" ] && [ -f "/check/tests/$LABBOX_CHAPTER/check.py" ]; then
  python /check/tests/$LABBOX_CHAPTER/check.py
else
  for f in /check/tests/*/check.py; do python "$f"; done
fi
