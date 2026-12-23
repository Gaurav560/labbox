#!/usr/bin/env bash
# Chapter 8: the urgent fix with a stash, then the junk removed.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/08-stash/trails
git stash
git switch main
sed -i 's/Sahyadry/Sahyadri/' README.md
git commit -am "Fix the spelling of Sahyadri"
git switch feature/lohagad
git stash pop
git clean -f -d preview draft.tmp
