#!/usr/bin/env bash
# Chapter 2 setup. Both repositories start with the same two commits. In practice: a new contact page, a reworded
# README, and two edits in trails.md of which only one is finished. In trails: a new file to commit, and two changed
# files of which only one belongs in the next commit.
set -euo pipefail
source /lab/setup/common.sh
fresh 02-commits
start() {
  git init -q "$1"
  cd "$1"
  trails_v1
  printf 'Ideas for later:\n- a map page\n' > notes.txt
  git add README.md notes.txt
  commit "2026-11-02T09:00:00+05:30" "Add the README and a notes file"
  git add trails.md
  commit "2026-11-02T09:30:00+05:30" "Add Rajmachi and Kalsubai"
}
( start practice
  printf 'Write to us: hello@trails.example\n' > contact.md
  sed -i 's/written by people who walked them/written by three friends who walked them/' README.md
  sed -i 's/^- Distance: 15 km$/- Distance: about 15 km/' trails.md
  printf '\n## Tikona\n- Distance: ask Meera\n' >> trails.md )
( start trails
  cat > rules.md <<'MD'
# Safety rules

1. Tell someone where you are going.
2. Carry two litres of water.
3. Start back before 3 pm.
MD
  cat >> trails.md <<'MD'

## Harishchandragad
- Distance: 14 km
- Difficulty: hard
- Best season: September to February
MD
  printf -- '- ask Ravi about the night trek\n' >> notes.txt )
ready 02-commits
