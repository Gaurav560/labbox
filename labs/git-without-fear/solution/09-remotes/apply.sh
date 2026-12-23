#!/usr/bin/env bash
# Chapter 9: Ravi's commit pulled, then a trail of your own pushed.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/09-remotes/trails
git fetch
git pull
printf '\n## Visapur\n- Distance: 9 km\n- Difficulty: moderate\n' >> trails.md
git commit -am "Add Visapur"
git push
