#!/usr/bin/env bash
# Chapter 13: the .gitignore, and the tag of the first release.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/13-good-habits/trails
printf 'node_modules/\n*.log\n.env\n' > .gitignore
git add .gitignore
git commit -m "Ignore dependencies, logs and secrets"
git tag -a v1.0 -m "First release" d102693
