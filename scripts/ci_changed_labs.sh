#!/usr/bin/env bash
# CI: build the base images and every lab changed since $BASE (default origin/main), then test-lab each.
# A change under images/ or tools/templates/ (or to this script) tests every lab, except images/docker, images/kube and images/egress: the
# first two serve only Sysbox labs (which CI runners cannot run) and the egress proxy is not a lab base.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE="${BASE:-origin/main}"
PY="${PYTHON:-python}"
cd "$ROOT"
changed="$(git diff --name-only "$BASE"...HEAD | grep -vE '^images/(docker|kube|egress)/' || true)"
if echo "$changed" | grep -qE '^(images/|tools/templates/|scripts/ci_changed_labs\.sh|backend/app/(checker|containers|services|labs)\.py)'; then
  labs="$(ls -d labs/*/ | xargs -n1 basename)"
else
  labs="$(echo "$changed" | grep -oE '^labs/[^/]+' | sort -u | xargs -rn1 basename || true)"
fi
if [ -z "$labs" ]; then echo "No lab changed."; exit 0; fi
# Every base a lab image can start from (as scripts/build_lab_images.sh builds them; ai-python shares images/base/lab).
for base in base python java node go rust checker ai-python; do
  tag="$(awk -v b="$base" '$1 == b {print $2}' images/tags)"
  if [ "$base" = ai-python ]; then docker build -q -t "labbox/$base:$tag" -f "images/$base/Dockerfile" images >/dev/null
  else docker build -q -t "labbox/$base:$tag" "images/$base" >/dev/null; fi
done
# Some lab images start from another lab's image (FROM labbox/<lab>:<tag>), and a lab without a Dockerfile uses another
# lab's image: build those first, once, parents before children.
lab_of_image() { grep -lE "^image: $1\$" labs/*/lab.yaml 2>/dev/null | grep -v "^labs/$2/" | head -1 | cut -d/ -f2; }
built=" "
ensure_image_of() { # lab: build the images this lab's image depends on (not the lab's own; test-lab builds that)
  local lab="$1" from parent image
  if [ -f "labs/$lab/Dockerfile" ]; then
    from="$(grep -m1 -oE '^FROM labbox/[a-z0-9-]+:v[0-9]+' "labs/$lab/Dockerfile" | cut -d' ' -f2 || true)"
    parent="${from:+$(lab_of_image "$from" "$lab")}"
  else
    image="$(grep -E '^image:' "labs/$lab/lab.yaml" | awk '{print $2}')"
    parent="$(lab_of_image "$image" "$lab")"
  fi
  [ -n "$parent" ] && [ -f "labs/$parent/Dockerfile" ] || return 0
  case "$built" in *" $parent "*) return 0 ;; esac
  ensure_image_of "$parent"
  echo "==> Building $parent's image first (needed by $lab)"
  docker build -q -t "$(grep -E '^image:' "labs/$parent/lab.yaml" | awk '{print $2}')" "labs/$parent" >/dev/null
  built="$built$parent "
}
grep -hE '^\s+image:' $(printf 'labs/%s/lab.yaml ' $labs) 2>/dev/null | awk '{print $2}' | sort -u | xargs -rn1 docker pull -q || true
status=0
for lab in $labs; do
  [ -f "labs/$lab/lab.yaml" ] || continue  # deleted
  # Docker and Kubernetes labs need Sysbox, which CI runners do not have: they are tested on the laptop (test-lab).
  if grep -q '^runtime: sysbox' "labs/$lab/lab.yaml" && ! docker info --format '{{json .Runtimes}}' | grep -q sysbox-runc; then
    echo "==> $lab: skipped (needs Sysbox; tested with scripts/labbox test-lab on a machine that has it)"
    continue
  fi
  echo "==> $lab"
  ensure_image_of "$lab" || { echo "Could not build the image $lab starts from"; status=1; continue; }
  # As root, like nothing else here: the backend hands workspace and service files to the learner's uid 1000, as the
  # live server's backend (itself uid 1000) does. As the runner's user (uid 1001) that hand-over fails, and checks,
  # setups, Postgres and Redis then cannot write their own files.
  # A lab without a Dockerfile runs on another lab's image, built just above: test it on that image.
  nobuild=(); [ -f "labs/$lab/Dockerfile" ] || nobuild=(--no-build)
  sudo -E env "PATH=$PATH" "$(command -v "$PY")" tools/labbox_cli.py test-lab "$lab" "${nobuild[@]}" || status=1
done
exit $status
