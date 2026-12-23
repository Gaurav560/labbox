#!/usr/bin/env bash
# Chapter 12: the tree of the last commit, and the blob of trails.md.
# Used only by the tests of this lab: the tasks of this chapter, done the way the chapter teaches it.
set -euo pipefail
export HOME=/home/learner
cd /workspace/12-inside-git/trails
git rev-parse 'HEAD^{tree}' > ../answer-tree.txt
git rev-parse HEAD:trails.md > ../answer-blob.txt
