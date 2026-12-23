#!/usr/bin/env bash
# Build the shared base images (images/*, in dependency order), then every lab in labs/*/
# using the image tag from its lab.yaml.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# egress: the package proxy that runs next to labs with workspace.packages (not a base of any lab).
# docker, kube: machines with their own Docker Engine, and k3s on it (runtime: sysbox; needs Sysbox on the host).
for base in base python java node go rust checker ai-python egress docker kube; do
  tag="$(awk -v b="$base" '$1 == b {print $2}' "$ROOT/images/tags")"
  echo "==> Building labbox/$base:$tag"
  if [ "$base" = ai-python ]; then  # shares images/base/lab, so it builds from images/
    docker build -t "labbox/$base:$tag" -f "$ROOT/images/$base/Dockerfile" "$ROOT/images"
  else
    docker build -t "labbox/$base:$tag" "$ROOT/images/$base"
  fi
done
for dir in "$ROOT"/labs/*/; do
  [ -f "$dir/Dockerfile" ] || continue
  image="$(grep -E '^image:' "$dir/lab.yaml" | awk '{print $2}')"
  if [ -z "$image" ]; then
    echo "No image in $dir/lab.yaml" >&2; exit 1
  fi
  echo "==> Building $image from $dir"
  docker build -t "$image" "$dir"
done
echo "All images built."
