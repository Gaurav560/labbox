#!/usr/bin/env bash
# Chapter 4: the monsoon page on its own branch, then merged.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/04-branches/trails
git switch -c feature/monsoon
echo "Monsoon treks: carry a raincoat and check the forecast" > monsoon.md
git add monsoon.md
git commit -m "Add a monsoon page"
git switch main
git merge --no-edit feature/monsoon
