#!/usr/bin/env bash
# Chapter 10 setup: two servers, each with your clone, ready for a pull request: practice for a tips page, trails for
# the Torna trail.
set -euo pipefail
source /lab/setup/common.sh
fresh 10-pull-request
for name in practice trails; do
  git init -q "$name-start"
  ( cd "$name-start"
    trails_v1
    git add README.md trails.md
    commit "2026-11-18T09:00:00+05:30" "Add the README and two trails" )
  git clone -q --bare "$name-start" "server/$name.git"
  rm -rf "$name-start"
  git clone -q "server/$name.git" "$name"
done
ready 10-pull-request
