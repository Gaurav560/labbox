#!/usr/bin/env bash
# Build the shared base images (images/*, in dependency order), then every lab in labs/*/
# using the image tag from its lab.yaml.
#
#   scripts/build_lab_images.sh             build everything (Docker's cache makes unchanged images quick)
#   scripts/build_lab_images.sh --missing   only images this machine does not have, or has from other sources
#                                           (the label labbox.source, see scripts/image_source.sh)
#   scripts/build_lab_images.sh --list      print what --missing would build, and build nothing
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SOURCE="$ROOT/scripts/image_source.sh"
MODE="${1:-all}"
case "$MODE" in all|--missing|--list) ;; *) sed -n 2,9p "$0"; exit 2 ;; esac

build() { # image, fingerprint, docker build arguments...
  local image="$1" source="$2" have start=$SECONDS
  shift 2
  have="$(docker image inspect -f '{{index .Config.Labels "labbox.source"}}' "$image" 2>/dev/null || true)"
  if [ "$MODE" != all ] && [ "$have" = "$source" ]; then return; fi
  if [ "$MODE" = --list ]; then echo "$image"; return; fi
  echo "==> Building $image"
  docker build -q -t "$image" --label "labbox.source=$source" "$@" >/dev/null
  echo "    done in $((SECONDS - start)) s"
}

# egress: the package proxy that runs next to labs with workspace.packages (not a base of any lab).
# docker, kube: machines with their own Docker Engine, and k3s on it (runtime: sysbox; needs Sysbox on the host).
for base in base python java node go rust checker ai-python egress docker kube; do
  tag="$(awk -v b="$base" '$1 == b {print $2}' "$ROOT/images/tags")"
  if [ "$base" = ai-python ]; then  # shares images/base/lab, so it builds from images/
    build "labbox/$base:$tag" "$("$SOURCE" base "$base")" -f "$ROOT/images/$base/Dockerfile" "$ROOT/images"
  else
    build "labbox/$base:$tag" "$("$SOURCE" base "$base")" "$ROOT/images/$base"
  fi
done

declare -A built=()
build_lab() { # lab id; a lab whose image starts from another lab's image comes after that one
  local lab="$1" image parent
  [ -z "${built[$lab]:-}" ] || return 0
  built[$lab]=1
  [ -f "$ROOT/labs/$lab/Dockerfile" ] || return 0
  # Every LabBox image it names: the first FROM may be a build stage (the MCP Inspector's Node), and the lab it starts from comes later.
  for parent in $(awk 'toupper($1) == "FROM" {print $2}' "$ROOT/labs/$lab/Dockerfile" | sed -n 's#^labbox/\([a-z0-9-]*\):.*#\1#p'); do
    if [ -d "$ROOT/labs/$parent" ]; then build_lab "$parent"; fi
  done
  image="$(grep -E '^image:' "$ROOT/labs/$lab/lab.yaml" | awk '{print $2}')"
  if [ -z "$image" ]; then
    echo "No image in labs/$lab/lab.yaml" >&2; exit 1
  fi
  build "$image" "$("$SOURCE" lab "$lab")" "$ROOT/labs/$lab"
}
for dir in "$ROOT"/labs/*/; do build_lab "$(basename "$dir")"; done
[ "$MODE" = --list ] || echo "All images built."
