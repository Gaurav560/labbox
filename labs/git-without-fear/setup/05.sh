#!/usr/bin/env bash
# Chapter 5 setup. practice: main and one branch changed the same line (one conflict). trails: two branches that
# changed the same lines as main (two merges, two conflicts).
set -euo pipefail
source /lab/setup/common.sh
fresh 05-merge-conflicts
start() {
  git init -q "$1"
  cd "$1"
  trails_v1
  git add README.md trails.md
  commit "2026-11-11T09:00:00+05:30" "Add the README and two trails"
}
( start practice
  git switch -q -c season
  who Ravi
  sed -i 's/^- Best season: October to February$/- Best season: October to March/' trails.md
  git add trails.md
  commit "2026-11-11T19:00:00+05:30" "Kalsubai is good until March"
  git switch -q main
  who Asha
  sed -i 's/^- Best season: October to February$/- Best season: November to February/' trails.md
  git add trails.md
  commit "2026-11-12T09:00:00+05:30" "Kalsubai's season starts in November" )
( start trails
  # Ravi re-measured Rajmachi with GPS, on his branch.
  git switch -q -c ravi/rajmachi
  who Ravi
  sed -i 's/^- Distance: 15 km$/- Distance: 16 km/' trails.md
  git add trails.md
  commit "2026-11-11T18:00:00+05:30" "Rajmachi is 16 km by GPS"
  # Meera adds a photo credit line to the README, on her branch.
  git switch -q main
  git switch -q -c meera/readme
  who Meera
  printf '\nPhotos by Meera.\n' >> README.md
  git add README.md
  commit "2026-11-12T10:00:00+05:30" "Credit the photos"
  # Meanwhile on main, Asha changed the same two places.
  git switch -q main
  who Asha
  sed -i 's/^- Distance: 15 km$/- Distance: 15.5 km/' trails.md
  git add trails.md
  commit "2026-11-12T11:00:00+05:30" "Rajmachi is 15.5 km from the map"
  printf '\nMaps by Asha.\n' >> README.md
  git add README.md
  commit "2026-11-12T12:00:00+05:30" "Credit the maps" )
ready 05-merge-conflicts
