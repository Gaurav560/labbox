#!/usr/bin/env bash
# checks.py checks chapters 1 to 6, 11, 12 and 16 to 18; check.py the others. Both take their advice from tips.py.
# LABBOX_CHAPTER (set by LabBox) limits both to one chapter: the one that has it runs, the other has nothing to do.
cd /check/workspace
python /check/tests/checks.py
python /check/tests/check.py
