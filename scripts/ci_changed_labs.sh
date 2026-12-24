#!/usr/bin/env bash
# CI: every lab that differs from $BASE (default origin/main) is tested: its starter must fail, its solution must pass.
#
#   scripts/ci_changed_labs.sh --list     the changed labs as a JSON list for a GitHub Actions matrix (["none"]: no lab changed)
#   scripts/ci_changed_labs.sh <lab>...   build what these labs' images start from, then test-lab each of them
#   scripts/ci_changed_labs.sh            both in one go, one lab after the other
#
# On GitHub every lab has a runner of its own (.github/workflows/labs.yml): the images of all labs together do not fit on the
# disk of one, and one after the other they would take hours.
# A change under images/ or tools/templates/ (or to this script) tests every lab, except images/docker, images/kube and
# images/egress: the first two serve only Sysbox labs (which CI runners cannot run) and the egress proxy is not a lab base.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${PYTHON:-python}"
cd "$ROOT"

changed_labs() {
  local changed
  changed="$(git diff --name-only "${BASE:-origin/main}"...HEAD | grep -vE '^images/(docker|kube|egress)/' || true)"
  if grep -qE '^(images/|tools/templates/|scripts/ci_changed_labs\.sh|backend/app/(checker|containers|services|labs)\.py)' <<<"$changed"; then
    ls -d labs/*/ | xargs -n1 basename
  else
    grep -oE '^labs/[^/]+' <<<"$changed" | sort -u | xargs -rn1 basename || true
  fi | while read -r lab; do if [ -f "labs/$lab/lab.yaml" ]; then echo "$lab"; fi; done  # not the deleted ones
}

lab_image() { awk '$1 == "image:" && /^image:/ {print $2}' "labs/$1/lab.yaml"; }
ours() { grep -E '^(FROM|COPY|ADD) ' "$1" | grep -oE 'labbox/[a-z0-9-]+:v[0-9]+' | sort -u || true; }  # LabBox images a Dockerfile uses

done_images=" "
ensure() { # an image such as labbox/python:v2: build it, and first what it starts from (a base in images/, or another lab's image)
  local image="$1" name folder="" context dep lab
  case "$done_images" in *" $image "*) return 0 ;; esac
  name="${image#labbox/}"; name="${name%%:*}"
  if [ -f "images/$name/Dockerfile" ]; then
    folder="images/$name"
  else
    for lab in labs/*/; do
      if [ -f "${lab}Dockerfile" ] && [ "$(lab_image "$(basename "$lab")")" = "$image" ]; then folder="${lab%/}"; break; fi
    done
  fi
  if [ -z "$folder" ]; then echo "Nothing here builds $image" >&2; return 1; fi
  for dep in $(ours "$folder/Dockerfile"); do ensure "$dep" || return 1; done
  context="$folder"; if [ "$name" = ai-python ]; then context=images; fi  # it shares images/base/lab
  echo "==> Building $image"
  docker build -q -t "$image" -f "$folder/Dockerfile" "$context" >/dev/null || return 1
  done_images="$done_images$image "
}

test_one() {
  local lab="$1" dep nobuild=()
  echo "==> $lab"
  # Docker and Kubernetes labs need Sysbox, which CI runners do not have: they are tested on the laptop (test-lab).
  if grep -q '^runtime: sysbox' "labs/$lab/lab.yaml" && ! docker info --format '{{json .Runtimes}}' | grep -q sysbox-runc; then
    echo "    skipped (needs Sysbox; tested with scripts/labbox test-lab on a machine that has it)"
    return 0
  fi
  if [ -f "labs/$lab/Dockerfile" ]; then
    for dep in $(ours "labs/$lab/Dockerfile"); do ensure "$dep" || return 1; done  # test-lab builds the lab's own image
  else
    nobuild=(--no-build)  # a lab without a Dockerfile runs on another lab's image
    ensure "$(lab_image "$lab")" || return 1
  fi
  if grep -qE '^ +mode: live' "labs/$lab/lab.yaml"; then ensure "labbox/checker:$(awk '$1 == "checker" {print $2}' images/tags)" || return 1; fi
  awk '/^ +image:/ && $2 !~ /^labbox\// {print $2}' "labs/$lab/lab.yaml" | sort -u | xargs -rn1 docker pull -q || return 1  # its services
  # As root, like nothing else here: the backend hands workspace and service files to the learner's uid 1000, as the
  # live server's backend (itself uid 1000) does. As the runner's user (uid 1001) that hand-over fails, and checks,
  # setups, Postgres and Redis then cannot write their own files.
  sudo -E env "PATH=$PATH" "$(command -v "$PY")" tools/labbox_cli.py test-lab "$lab" "${nobuild[@]}"
}

if [ "${1:-}" = --list ]; then
  changed_labs | "$PY" -c 'import json, sys; print(json.dumps(sys.stdin.read().split() or ["none"]))'
  exit 0
fi
if [ $# -eq 0 ]; then
  mapfile -t labs < <(changed_labs)
  set -- "${labs[@]:-none}"
fi
status=0
for lab in "$@"; do
  if [ "$lab" = none ]; then echo "No lab changed."; continue; fi
  if [ ! -f "labs/$lab/lab.yaml" ]; then echo "There is no lab $lab" >&2; status=1; continue; fi
  test_one "$lab" || { echo "FAILED: $lab" >&2; status=1; }
done
exit $status
