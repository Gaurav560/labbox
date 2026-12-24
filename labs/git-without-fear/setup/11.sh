#!/usr/bin/env bash
# Chapter 11 setup: in every repository main moved on while branches grew. trails: feature/sinhagad with three small
# commits. practice: feature/torna (two commits), feature/tikona (three commits), and feature/maps, an unfinished page
# with one correction that main needs now. conflict: fix/readme, which changed the same line as main and is already
# pushed to a server of its own.
set -euo pipefail
source /lab/setup/common.sh
fresh 11-rebase
start() {
  git init -q "$1"
  cd "$1"
  trails_v1
  git add README.md trails.md
  commit "2026-11-19T09:00:00+05:30" "Add the README and two trails"
}
main_moves_on() {
  git switch -q main
  who Asha
  printf 'Start early. Carry water.\n' > tips.md
  git add tips.md
  commit "2026-11-19T11:00:00+05:30" "Add trekking tips"
  sed -i 's/Sahyadri hills/Sahyadri hills of Maharashtra/' README.md
  git add README.md
  commit "2026-11-19T11:30:00+05:30" "Say where the Sahyadri are"
}
( start practice
  who Meera
  git switch -q -c feature/torna
  printf '\n## Torna\n' >> trails.md
  git add trails.md
  commit "2026-11-19T09:10:00+05:30" "Add Torna heading"
  printf -- '- Distance: 7 km\n- Difficulty: moderate\n' >> trails.md
  git add trails.md
  commit "2026-11-19T09:20:00+05:30" "fix"
  git switch -q main
  git switch -q -c feature/tikona
  printf '\n## Tikona\n- Distance: 4 km\n' >> trails.md
  git add trails.md
  commit "2026-11-19T09:30:00+05:30" "Add Tikona"
  sed -i 's/^- Distance: 4 km$/- Distance: 4.5 km/' trails.md
  git add trails.md
  commit "2026-11-19T09:40:00+05:30" "oops, 4.5"
  printf -- '- Difficulty: easy\n' >> trails.md
  git add trails.md
  commit "2026-11-19T09:50:00+05:30" "more tikona"
  git switch -q main
  git switch -q -c feature/maps
  printf '# Maps\n\nRajmachi: to do\n' > maps.md
  git add maps.md
  commit "2026-11-19T10:00:00+05:30" "Start a page for maps"
  sed -i 's/^- Best season: June to September$/- Best season: June to October/' trails.md
  git add trails.md
  commit "2026-11-19T10:10:00+05:30" "Correct Rajmachi's season"
  main_moves_on
  git switch -q feature/torna )
( start conflict
  who Meera
  git switch -q -c fix/readme
  sed -i 's/written by people who walked them/written by three friends/' README.md
  git add README.md
  commit "2026-11-19T10:30:00+05:30" "Say who writes Trails"
  main_moves_on
  git init -q --bare ../server/conflict.git
  git remote add origin ../server/conflict.git
  git push -q -u origin main fix/readme
  git switch -q fix/readme )
( start trails
  git switch -q -c feature/sinhagad
  who Meera
  printf '\n## Sinhagad\n' >> trails.md
  git add trails.md
  commit "2026-11-19T10:00:00+05:30" "wip"
  printf -- '- Distance: 6 km\n- Difficulty: moderate\n' >> trails.md
  git add trails.md
  commit "2026-11-19T10:10:00+05:30" "wip again"
  printf -- '- Best season: all year\n' >> trails.md
  git add trails.md
  commit "2026-11-19T10:20:00+05:30" "done Sinhagad"
  main_moves_on
  git switch -q feature/sinhagad )
ready 11-rebase
