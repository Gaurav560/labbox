#!/usr/bin/env bash
# Chapter 1: the first repository and the first commit.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/01-why-version-control/trails
git init
git add README.md trails.md
git commit -m "Add the README and the first two trails"
