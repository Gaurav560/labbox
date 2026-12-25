#!/usr/bin/env bash
# The app did not start: is it the list of endpoints? Prints what is wrong, or nothing.
# $1: the copy of the learner's project, $2: the log
if grep -q "'value' must only contain valid chars" "$2"; then
  line=$(grep -rhE '^ *(management\.endpoints\.web\.exposure\.)?(include|exclude) *[=:]' "$1/src/main/resources" 2>/dev/null | head -1 | sed -E 's/^ +//; s/ +$//')
  echo "the app does not start: Spring cannot read the list of endpoints${line:+ in this line: $line}. The names stand behind each other with a comma between them."
fi
