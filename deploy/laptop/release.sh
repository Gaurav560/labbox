#!/usr/bin/env bash
# Put one commit live (deploy/laptop/README.md): build it in its own folder, migrate, switch, check, and switch
# back if the check fails. The deploy timer runs it when the production branch moves; `prod deploy` by hand.
#
#   deploy/laptop/release.sh <commit>
set -euo pipefail

PROD=/srv/labbox/prod
SRC="$PROD/src"
LOG="$PROD/deploy.log"
HEALTH_URL=http://127.0.0.1:8100/api/health
PAGE_URL=http://127.0.0.1:8180/
KEEP=3  # releases kept on disk (the live one and the one before it are never removed)
SERVICES=(labbox-prod.service labbox-prod-worker.service labbox-prod-caddy.service)

[ $# -eq 1 ] || { echo "Usage: $0 <commit>" >&2; exit 2; }
exec 9>"$PROD/deploy.lock"
flock -n 9 || { echo "Another deploy is running." >&2; exit 1; }
# The logger closes its copy of the lock (fd 9): otherwise it, or anything still writing to it, keeps the lock
# after this script has ended, and the next deploy is refused with "Another deploy is running".
exec > >(exec 9>&-; while IFS= read -r line; do printf '%s %s\n' "$(date '+%F %T')" "$line"; done | tee -a "$LOG") 2>&1

say() { printf '==> %s\n' "$*"; }
live_env() { set -a; . "$PROD/shared/.env"; set +a; }
release_of() { basename "$(readlink -f "$1" 2>/dev/null)" 2>/dev/null || true; }

git -C "$SRC" fetch -q origin
SHA="$(git -C "$SRC" rev-parse --verify "$1^{commit}")"
DIR="$PROD/releases/$SHA"
PREV="$(release_of "$PROD/current")"
[ -d "$PROD/releases/$PREV" ] || PREV=""

if [ "$SHA" = "$PREV" ]; then
  say "${SHA:0:12} is already live."
  exit 0
fi
say "Release ${SHA:0:12} ($(git -C "$SRC" log -1 --format=%s "$SHA")); live now: ${PREV:0:12}"
# Older commits name lab machines like development's (lab-u1-...): live and development would stop each
# other's machines. Only commits that know INSTANCE may go live.
if ! git -C "$SRC" show "$SHA:backend/app/config.py" | grep -q '^    INSTANCE: str'; then
  say "REFUSED: ${SHA:0:12} predates the INSTANCE setting (27 November); deploy a newer commit."
  exit 1
fi

build() {
  if [ -f "$DIR/.built" ]; then
    say "Already built"
    return
  fi
  [ -d "$DIR" ] || git -C "$SRC" worktree add -q --detach "$DIR" "$SHA"
  say "Backend packages"
  [ -x "$DIR/backend/.venv/bin/python" ] || /usr/bin/python3.12 -m venv "$DIR/backend/.venv"
  "$DIR/backend/.venv/bin/pip" install -q --disable-pip-version-check -r "$DIR/backend/requirements.txt"
  ln -sfn "$PROD/shared/.env" "$DIR/backend/.env"
  say "Frontend build"
  (cd "$DIR/frontend" && npm ci --no-audit --no-fund --loglevel=error && npm run build --silent)
  # Learners who already started a lab get its changed starter files, except those they edited (app/containers.py).
  say "Starter files that earlier releases had"
  (live_env && cd "$DIR" && scripts/labbox starter-history)
  # The content standard first; the images are checked after the image step, which builds a new image version
  # (validate with Docker fails on a tag that is not built yet). Only the failures are printed.
  say "Labs meet the standard"
  (live_env && cd "$DIR" && scripts/labbox validate --strict --no-docker | awk '!/^✓/')
  touch "$DIR/.built"
}

images() {
  [ -n "$PREV" ] || { say "First release: lab images as built on this machine"; return; }
  # Every image carries a fingerprint of its sources (label labbox.source, scripts/image_source.sh): only images that
  # this machine does not have, or has from other sources, are built, bases first. New images get new tags
  # (images/tags, lab.yaml), so the live release keeps its own while they build. A small server needs an hour or more
  # when a base changed; images copied from the laptop beforehand are recognised and not built again
  # (deploy/aws/README.md, "New lab images").
  local missing
  missing="$("$DIR/scripts/build_lab_images.sh" --list)"
  if [ -z "$missing" ]; then
    say "Every image is already on this machine"
    return
  fi
  say "Images to build: $(wc -l <<<"$missing") ($(tr '\n' ' ' <<<"$missing"))"
  # A full disk in the middle of a build would hurt the live site too, so look first: all 41 images take 14.3 GB (24
  # December), about 0.35 GB each, and building needs some room of its own. The old release keeps its images meanwhile.
  local free need
  free="$(df -BG --output=avail "$(docker info -f '{{.DockerRootDir}}')" | tail -1 | tr -dc 0-9)"
  need=$(( $(wc -l <<<"$missing") * 35 / 100 + 6 ))
  if [ "$free" -lt "$need" ]; then
    say "NOT ENOUGH DISK for the new images: $free GB free, about $need GB needed. Make the disk larger or remove old images (deploy/aws/README.md), then deploy again."
    return 1
  fi
  "$DIR/scripts/build_lab_images.sh" --missing
}

service_images() {
  # Databases and other services of the labs (postgres:19, redis:8.12.2) come from their registries. They are fetched before
  # the switch: right after it, a learner's machine would have to wait for a download.
  say "Service images"
  (live_env && cd "$DIR" && scripts/labbox jobs --run images)
}

migrate() {
  say "Database migrations (additive only)"
  (live_env && cd "$DIR/backend" && .venv/bin/python -c 'from app.db import init_db; init_db()')
}

switch_to() { # release folder name
  ln -sfn "$PROD/releases/$1" "$PROD/current.new"
  mv -Tf "$PROD/current.new" "$PROD/current"
  # UVICORN_TIMEOUT_KEEP_ALIVE: Caddy keeps an idle connection to the backend for two minutes. uvicorn closed it after 5 seconds, and a
  # save or a Check that Caddy sent in that very moment ended with 502 (2 of 420 at that moment, measured on 25 December).
  (umask 077; printf 'RELEASE=%s\nUVICORN_TIMEOUT_KEEP_ALIVE=130\n' "$1" > "$PROD/shared/release.env")
  systemctl --user enable -q "${SERVICES[@]}"
  systemctl --user restart "${SERVICES[@]}"
}

healthy() { # commit; up to about three minutes
  local want="$1" i
  for i in $(seq 90); do
    if curl -fsS -m 5 "$HEALTH_URL" 2>/dev/null | python3 -c "
import json, sys
h = json.load(sys.stdin)
sys.exit(0 if h.get('release') == '$want' and h.get('docker') and h.get('database') and h.get('shared_state') else 1)
" 2>/dev/null && curl -fsS -m 5 "$PAGE_URL" 2>/dev/null | grep -q 'id="root"'; then
      return 0
    fi
    sleep 2
  done
  return 1
}

prune() {
  local keep=0 d name
  for d in $(ls -1td "$PROD"/releases/*/ 2>/dev/null); do
    name="$(basename "$d")"
    if [ "$name" = "$SHA" ] || [ "$name" = "$PREV" ]; then
      continue
    fi
    keep=$((keep + 1))
    if [ "$keep" -gt $((KEEP - 2)) ]; then
      git -C "$SRC" worktree remove --force "$d" 2>/dev/null || rm -rf "$d"
    fi
  done
  git -C "$SRC" worktree prune
}

# Steps run at the top level so `set -e` stops at the first error (it is off inside `step || ...`); the exit
# trap then marks the commit as failed. Nothing has changed for learners until the switch.
STEP=""
on_exit() {
  local rc=$?
  if [ "$rc" -ne 0 ] && [ -n "$STEP" ]; then
    echo "$SHA" > "$PROD/failed"
    say "FAILED during $STEP; the live site is unchanged (${PREV:0:12})"
  fi
}
trap on_exit EXIT

STEP=build; build
STEP="lab images"; images
STEP="service images"; service_images
STEP="lab images check"; say "Every lab image is here"
(live_env && cd "$DIR" && scripts/labbox validate --strict | awk '!/^✓/')
STEP=migrations; migrate
STEP=""
say "Switching to ${SHA:0:12}"
switch_to "$SHA"
if healthy "$SHA"; then
  echo "$SHA" > "$PROD/last-good"
  [ -n "$PREV" ] && echo "$PREV" > "$PROD/previous"
  # A rollback keeps its hold on the newer commit (prod rollback wrote it to failed).
  if [ "$(cat "$PROD/failed" 2>/dev/null)" = "$SHA" ]; then rm -f "$PROD/failed"; fi
  prune
  say "LIVE: ${SHA:0:12}"
  exit 0
fi
say "Health check failed: journalctl --user -u labbox-prod -n 100"
echo "$SHA" > "$PROD/failed"
if [ -n "$PREV" ]; then
  say "Switching back to ${PREV:0:12}"
  switch_to "$PREV"
  healthy "$PREV" && say "Back on ${PREV:0:12}" || say "The previous release is not healthy either"
fi
exit 1
