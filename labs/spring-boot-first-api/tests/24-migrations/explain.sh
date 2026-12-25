#!/usr/bin/env bash
# The app did not start: is it because Flyway does not see a migration file? Prints what is wrong with it, or nothing.
# $1: the copy of the learner's project
cd "$1/src/main/resources" || exit 0
for f in db/migration/*; do
  n=$(basename "$f")
  case "$n" in [Vv]*|*.sql) ;; *) continue;; esac   # a note such as TODO.txt is no migration
  ls db/migration | grep -qE "^V$(printf '%s' "$n" | tr -dc '0-9._' | sed -E 's/^([0-9]+).*/\1/')__.+\.sql$" && continue   # the right file is there as well, so this name is not the reason
  if ! printf '%s' "$n" | grep -qE '^V[0-9]+([._][0-9]+)*__.+\.sql$'; then
    echo "Flyway does not run the file $n, because of its name: a migration is called V<version>__<description>.sql, with a capital V, two underscores and .sql at the end."
    exit 0
  fi
done
for f in $(find .. ../../.. -maxdepth 6 -name 'V[23]__*.sql' -not -path '*/target/*' 2>/dev/null); do
  case "$(realpath "$f")" in
    */src/main/resources/db/migration/*) ;;
    *) echo "The file $(basename "$f") is in the folder $(realpath --relative-to="$1" "$(dirname "$f")"), where Flyway does not look. Move it to src/main/resources/db/migration, next to V1."; exit 0;;
  esac
done
