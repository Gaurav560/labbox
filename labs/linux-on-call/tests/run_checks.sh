#!/usr/bin/env bash
# Live check, in the lab's own image: the learner's folder is mounted read-only at /check/workspace, and scripts run in copies.
cd /check/workspace
# Under a name of its own: a learner's script may stop every python3 (chapter 15), and that must not stop the check itself.
# In a subshell: this bash stays process 1 and clears away finished programs whose parent is gone, as in the lab's own machine.
( exec -a labcheck /usr/bin/python3 /check/tests/check.py )
