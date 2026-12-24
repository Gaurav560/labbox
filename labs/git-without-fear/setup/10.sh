#!/usr/bin/env bash
# Chapter 10 setup: two servers, each with your clone, ready for a pull request: practice for a tips page, trails for
# the Torna trail. And server/club/trail-signs.git, a project of other people, for the step about forks.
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
# The server notes every branch it receives, as a hosting platform does in its activity list. So Check can tell a branch
# that was pushed for review and deleted afterwards from one that was never pushed.
printf '#!/bin/sh\ncat >> received.txt\n' > server/trails.git/hooks/post-receive
chmod +x server/trails.git/hooks/post-receive
touch server/trails.git/received.txt
# The project of a hiking club: everyone may read it, and nobody can push to it. Pull request number 7, by a member, waits
# to be accepted. (GitHub keeps pull requests under refs/pull, too.)
( git init -q signs-start
  cd signs-start
  who Kavya
  printf '# Trail signs\n\nThe signs that the hiking club paints on rocks and trees.\n' > README.md
  printf '# Signs\n\n- Red dot: the main path\n- Yellow dot: a shorter way\n' > signs.md
  git add README.md signs.md
  commit "2026-11-18T07:00:00+05:30" "List the signs of the club"
  git switch -q -c report-a-sign
  printf '\nA sign is missing? Tell us at signs@club.example.\n' >> README.md
  git add README.md
  commit "2026-11-18T07:30:00+05:30" "Say where to report a missing sign"
  git switch -q main )
git clone -q --bare --single-branch signs-start server/club/trail-signs.git
git -C server/club/trail-signs.git fetch -q ../../../signs-start report-a-sign:refs/pull/7/head
rm -rf signs-start server/club/trail-signs.git/FETCH_HEAD
printf '#!/bin/sh\necho "You may read club/trail-signs, but you may not write to it."\nexit 1\n' > server/club/trail-signs.git/hooks/pre-receive
chmod +x server/club/trail-signs.git/hooks/pre-receive
ready 10-pull-request
