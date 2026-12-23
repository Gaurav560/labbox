#!/usr/bin/env bash
# Chapter 2: the safety rules, then the new trail without the scratch notes.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/02-commits/trails
git add rules.md
git commit -m "Add the safety rules"
git add trails.md
git commit -m "Add Harishchandragad"
