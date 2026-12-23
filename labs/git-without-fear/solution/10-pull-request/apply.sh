#!/usr/bin/env bash
# Chapter 10: the Torna branch pushed, corrected after the review, and merged.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/10-pull-request/trails
git switch -c feature/torna
printf '\n## Torna\n- Distance: 7 km\n- Difficulty: moderate\n' >> trails.md
git commit -am "Add Torna"
git push -u origin feature/torna
echo "- Best season: October to February" >> trails.md
git commit -am "Add the best season for Torna, from the review"
git push
git switch main
git merge --no-edit feature/torna
git push
