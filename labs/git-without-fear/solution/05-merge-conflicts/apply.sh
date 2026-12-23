#!/usr/bin/env bash
# Chapter 5: Ravi's distance, then both credits.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/05-merge-conflicts/trails
git merge ravi/rajmachi || true
sed -i '/^<<<<<<< /d; /^=======$/d; /^>>>>>>> /d; /^- Distance: 15.5 km$/d' trails.md
git add trails.md
git commit --no-edit
git merge meera/readme || true
sed -i '/^<<<<<<< /d; /^=======$/d; /^>>>>>>> /d' README.md
git add README.md
git commit --no-edit
