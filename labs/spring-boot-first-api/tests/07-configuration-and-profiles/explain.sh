#!/usr/bin/env bash
# The app did not start: is it a slip in the YAML, or a record that Spring does not know? Prints what is wrong, or nothing.
# $1: the copy of the learner's project, $2: the log
cd "$1/src/main" 2>/dev/null || exit 0
if grep -q "org.yaml.snakeyaml" "$2"; then
  twice=$(grep -m1 -oE "found duplicate key [A-Za-z0-9._-]+" "$2" | sed 's/.* //')
  for f in resources/*.yml resources/*.yaml; do
    [ -f "$f" ] || continue
    if [ -n "$twice" ] && [ "$(grep -cE "^ *$twice:" "$f")" -gt 1 ]; then
      echo "the app does not start, because $twice: stands twice in $(basename "$f"), in the lines $(grep -nE "^ *$twice:" "$f" | cut -d: -f1 | tr '\n' ' ' | sed 's/ $//; s/ / and /g'). YAML allows a name only once on the same level: put all its settings below the first one."
      exit
    fi
    line=$(grep -nE $'^ *\t' "$f" | head -1 | cut -d: -f1)
    if [ -n "$line" ]; then
      echo "the app does not start, because line $line of $(basename "$f") begins with a tab. YAML accepts only spaces there: the same number for all the lines of one level."
      exit
    fi
    line=$(grep -nE '^ *[A-Za-z][A-Za-z0-9._-]*:[^[:space:]]' "$f" | head -1)
    if [ -n "$line" ]; then
      echo "the app does not start, because in line ${line%%:*} of $(basename "$f") the space behind the colon is missing: $(printf '%s' "${line#*:}" | sed 's/^ *//'). (YAML itself often complains about the line below, which is right.)"
      exit
    fi
  done
  line=$(grep -m1 -A2 "mapping values are not allowed here" "$2" | grep -oE "line [0-9]+" | head -1)
  [ -z "$line" ] || echo "the app does not start, because YAML cannot read your settings from $line on. The lines of one level must all begin in the same column. Compare this line with the one above it."
elif grep -q "required a bean of type '.*ShopProperties' that could not be found" "$2"; then
  if ! grep -rqE "^ *@([a-z]+\.)*(ConfigurationPropertiesScan|EnableConfigurationProperties)\b" java; then
    echo "the app does not start: Spring has no ShopProperties for the constructor of ShopInfoController. ShopApiApplication has lost its @ConfigurationPropertiesScan, so nobody looks for the record."
  elif ! grep -rqE "^ *@([a-z]+\.)*ConfigurationProperties\b" java; then
    echo "the app does not start: Spring has no ShopProperties for the constructor of ShopInfoController. The record is not bound to the settings yet: the annotation above it is missing (step 2 of the task)."
  fi
fi
