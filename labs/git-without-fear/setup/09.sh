#!/usr/bin/env bash
# Chapter 9 setup: two servers. practice.git has two clones, yours (practice) and Meera's (meera), where a commit of
# hers waits to be pushed. trails.git has your clone (trails) and a commit Ravi pushed after you cloned.
set -euo pipefail
source /lab/setup/common.sh
fresh 09-remotes
start() {
  git init -q "$1-start"
  ( cd "$1-start"
    trails_v1
    git add README.md trails.md
    commit "2026-11-17T09:00:00+05:30" "Add the README and two trails" )
  git clone -q --bare "$1-start" "server/$1.git"
  rm -rf "$1-start"
  git clone -q "server/$1.git" "$1"
}
start practice
git clone -q server/practice.git meera
( cd meera
  git config set user.name Meera
  git config set user.email meera@trails.example
  who Meera
  printf '# Tips\n\n- Start early.\n' > tips.md
  git add tips.md
  commit "2026-11-17T19:00:00+05:30" "Add a tips page" )
start trails
# Ravi pushes from his own copy.
ravi=$(mktemp -d)
git clone -q server/trails.git "$ravi/trails"
( cd "$ravi/trails"
  who Ravi
  printf '\n## Harishchandragad\n- Distance: 14 km\n- Difficulty: hard\n' >> trails.md
  git add trails.md
  commit "2026-11-17T20:00:00+05:30" "Add Harishchandragad"
  git push -q origin main )
rm -rf "$ravi"
ready 09-remotes
