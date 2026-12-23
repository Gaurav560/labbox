#!/usr/bin/env bash
# checks.py checks chapters 1 to 6, 11, 12 and 16 to 18; check.py the others. Both take their advice from tips.py.
# LABBOX_CHAPTER (set by LabBox) limits checks.py to that chapter; check.py runs only for its own chapters.
cd /check/workspace
python /check/tests/checks.py
case "${LABBOX_CHAPTER:-}" in
  first-program|02-numbers-and-text|01-functions|03-decisions|04-loops|finding-bugs|sorting-and-comprehensions|counting-and-grouping|classes|modules-and-packages|testing) ;;
  *) python /check/tests/check.py ;;
esac
