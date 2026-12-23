#!/usr/bin/env bash
# Chapter 8 setup: two repositories with half-written work on a feature branch, and untracked files of which one must
# be kept. In trails, an urgent fix is needed on main.
set -euo pipefail
source /lab/setup/common.sh
fresh 08-stash
( git init -q practice
  cd practice
  printf '# Trails\n' > README.md
  printf '# Tips\n\n- Start early.\n' > tips.md
  git add README.md tips.md
  commit "2026-11-16T08:00:00+05:30" "Add the README and tips"
  git switch -q -c feature/gear
  printf '# Gear\n\n- Torch\n- Raincoat\n' > gear.md
  git add gear.md
  commit "2026-11-16T08:30:00+05:30" "Start a gear page"
  printf -- '- Pack a torch, because\n' >> tips.md
  mkdir export
  printf '<html>old export</html>\n' > export/gear.html
  printf 'scratch\n' > old-map.tmp
  printf '# Plans\n- ask Ravi to test the gear list\n' > plans.md )
( git init -q trails
  cd trails
  trails_v1
  sed -i 's/Sahyadri/Sahyadry/' README.md
  git add README.md trails.md
  commit "2026-11-16T09:00:00+05:30" "Add the README and two trails"
  git switch -q -c feature/lohagad
  printf '\n## Lohagad\n- Distance: 8 km\n' >> trails.md
  mkdir -p preview
  printf '<html>draft</html>\n' > preview/index.html
  printf 'scratch\n' > draft.tmp
  printf '# Ideas\n- a page for monsoon treks\n' > ideas.md )
ready 08-stash
