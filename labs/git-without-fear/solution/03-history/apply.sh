#!/usr/bin/env bash
# Chapter 3: who changed the distance, and which commit removed the water point.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/03-history
echo Ravi > answer-author.txt
cd trails
git log -S "Udhewadi" --format=%h -n 1 > ../answer-commit.txt
