#!/usr/bin/env bash
# Chapter 11: the branch on top of the latest main, then one commit.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/11-rebase/trails
git rebase main
git reset --soft main
git commit --author="Meera <meera@trails.example>" -m "Add Sinhagad"
