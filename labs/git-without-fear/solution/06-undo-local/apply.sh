#!/usr/bin/env bash
# Chapter 6: the secret out of the last commit, the accident thrown away.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/06-undo-local/trails
git restore trails.md
git rm --cached secrets.env
echo secrets.env >> .gitignore
git add .gitignore
git commit --amend --no-edit
