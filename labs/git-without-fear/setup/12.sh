#!/usr/bin/env bash
# Chapter 12 setup: a tiny repository to look inside (practice: one commit, a file and a folder), and the one for the
# tasks (trails: two commits).
set -euo pipefail
source /lab/setup/common.sh
fresh 12-inside-git
( git init -q practice
  cd practice
  printf 'Start early.\n' > tips.md
  mkdir maps
  printf 'Rajmachi: 15 km from Lonavala\n' > maps/rajmachi.md
  git add tips.md maps
  commit "2026-11-20T08:00:00+05:30" "Add tips and a map" )
( git init -q trails
  cd trails
  trails_v1
  git add README.md
  commit "2026-11-20T09:00:00+05:30" "Add the README"
  git add trails.md
  commit "2026-11-20T09:30:00+05:30" "Add Rajmachi and Kalsubai" )
ready 12-inside-git
