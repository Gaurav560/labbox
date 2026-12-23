#!/usr/bin/env bash
# Chapter 14: a clean history, the maps page merged, and v2.0 on the server.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/14-capstone/trails
git reset --soft origin/main
git commit --author="Ravi <ravi@trails.example>" -m "Add trekking tips"
git merge --no-edit feature/maps
git tag -a v2.0 -m "Release 2.0: maps"
git push origin main
git push origin v2.0
