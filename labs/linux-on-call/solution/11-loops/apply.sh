#!/usr/bin/env bash
# Does, in the learner's 11-loops folder, the task that is done with a loop at the prompt. (The scripts of this chapter are beside this file.)
set -euo pipefail
cd photos
for f in IMG_*.JPG; do
  [ -e "$f" ] || continue  # already renamed
  n=${f#IMG_}
  mv "$f" "sky-${n%.JPG}.jpg"
done
