#!/usr/bin/env bash
# Chapter 4 setup: a repository on main, ready for a feature branch (trails), and one to try things in (practice),
# where Meera already has a branch of her own.
set -euo pipefail
source /lab/setup/common.sh
fresh 04-branches
start() {
  git init -q "$1"
  cd "$1"
  trails_v1
  git add README.md
  commit "2026-11-10T09:00:00+05:30" "Add the README"
  git add trails.md
  commit "2026-11-10T09:30:00+05:30" "Add Rajmachi and Kalsubai"
}
( start practice
  git switch -q -c meera/tips
  who Meera
  printf '# Tips\n\n- Start early.\n- Tell someone where you are going.\n' > tips.md
  git add tips.md
  commit "2026-11-10T15:00:00+05:30" "Add a tips page"
  git switch -q main )
( start trails )
ready 04-branches
