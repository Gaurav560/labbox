#!/usr/bin/env bash
# Chapter 7: the pushed mistake reverted, the lost commit back on a branch.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/07-undo-shared/trails
git revert --no-edit bd200d6
git push
git branch rescued 4f03f4b
