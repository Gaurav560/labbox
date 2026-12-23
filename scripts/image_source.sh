#!/usr/bin/env bash
# A fingerprint of everything one image is built from. build_lab_images.sh writes it on the image as the label
# labbox.source, so a machine can tell whether an image it already has (built here or copied from another machine)
# is the one this checkout would build.
#
#   scripts/image_source.sh base <name>    images/<name>
#   scripts/image_source.sh lab <lab id>   the Dockerfile and the files it copies (warm/, setup/ and any single file)
#
# The fingerprint of the LabBox image it starts from is part of it, so a changed base also changes its labs.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
case "${1:-}" in
  base)
    cd "$ROOT/images"
    dockerfile="$2/Dockerfile"
    paths=("$2")
    [ "$2" = ai-python ] && paths+=(base/lab)  # it copies the small lab helper from images/base
    ;;
  lab)
    cd "$ROOT/labs/$2"
    dockerfile=Dockerfile
    paths=(Dockerfile)
    [ -f .dockerignore ] && paths+=(.dockerignore)
    # Every source of a COPY or ADD that is a path of this lab (not --from=another image).
    while read -r src; do if [ -e "$src" ]; then paths+=("$src"); fi; done < <(
      awk 'toupper($1) ~ /^(COPY|ADD)$/ && !/--from=/ {for (i = 2; i < NF; i++) if ($i !~ /^--/) print $i}' Dockerfile)
    ;;
  *) echo "Usage: $0 base <name> | lab <lab id>" >&2; exit 2 ;;
esac
{
  find "${paths[@]}" -type f ! -name '*.pyc' -printf '%m %p\n' | LC_ALL=C sort -k2 -u | while read -r mode path; do
    # Only "executable or not" of the mode: a checkout under another umask is still the same source.
    if [ $((0$mode & 0100)) -ne 0 ]; then x=x; else x=-; fi
    echo "$x $path $(git hash-object --no-filters "$path")"
  done
  while read -r parent; do
    if [ -d "$ROOT/images/$parent" ]; then echo "from $parent $("$ROOT/scripts/image_source.sh" base "$parent")"
    elif [ -d "$ROOT/labs/$parent" ]; then echo "from $parent $("$ROOT/scripts/image_source.sh" lab "$parent")"; fi
  done < <(awk 'toupper($1) == "FROM" {print $2}' "$dockerfile" | sed -n 's#^labbox/\([a-z0-9-]*\):.*#\1#p')
} | sha256sum | cut -c1-16
