#!/usr/bin/env bash
# Hidden checks for Build your own AI agent from scratch. Each chapter's checks are pytest files, run inside a temporary
# copy of that chapter's folder with a fake OpenAI-compatible server that answers from a script (no network, no cost).
# They print one @@RESULT line per task and never fail the run. LABBOX_CHAPTER (set by LabBox) limits the run to one chapter.
set -u
W=/check/workspace
T=/check/tests

# chapter id | project folder | tasks
CHAPTERS="
one-call|01-one-call|first_call history
first-tool|02-first-tool|tool_schema one_round
the-loop|03-the-loop|agent_loop step_limit
many-tools|04-many-tools|registry error_results
context-and-memory|05-context-and-memory|trim_context notes_memory
asking-before-acting|06-asking-before-acting|confirm_writes dry_run
seeing-and-testing|07-seeing-and-testing|step_trace scripted_tests
gearlog|08-gearlog|gearlog_cli final_run gearlog_chat
"

fail_all() { # tasks message
  local m; m=$(printf '%s' "$2" | sed 's/\\/\\\\/g; s/"/\\"/g' | tr '\n' ' ')
  for t in $1; do echo "@@RESULT {\"task\": \"$t\", \"passed\": false, \"message\": \"Not yet: $m\"}"; done
}

echo "$CHAPTERS" | while IFS='|' read -r chapter dir tasks; do
  [ -z "$chapter" ] && continue
  [ -n "${LABBOX_CHAPTER:-}" ] && [ "$LABBOX_CHAPTER" != "$chapter" ] && continue
  if [ ! -d "$W/$dir" ]; then fail_all "$tasks" "the folder $dir is missing from your workspace."; continue; fi
  work=/tmp/check/$chapter
  rm -rf "$work"; mkdir -p "$work"
  (cd "$W/$dir" && tar --exclude=__pycache__ --exclude=.venv --exclude=state --exclude=memory -cf - .) | (cd "$work" && tar -xf -)
  mkdir -p "$work/_checks"
  cp "$T/common"/*.py "$work/_checks/" && cp -r "$T/$chapter"/. "$work/_checks/"
  log=/tmp/check/$chapter.log
  (cd "$work" && timeout 200 python3 -m pytest -q -s -p no:cacheprovider --rootdir="$work/_checks" "$work/_checks" > "$log" 2>&1)
  results=$(grep -o '@@RESULT .*' "$log")
  printf '%s\n' "$results" | grep -v '^$'
  missing=""
  for t in $tasks; do printf '%s' "$results" | grep -q "\"task\": \"$t\"" || missing="$missing $t"; done
  if [ -n "$missing" ]; then
    why=$(grep -m1 -E "^E +[A-Za-z]+Error|SyntaxError|IndentationError|ModuleNotFoundError" "$log" | sed -E 's/^E +//' | cut -c1-220)
    fail_all "$missing" "the checks could not run your code: ${why:-see Output}."
    echo "---- $chapter: the last lines ----"; tail -20 "$log"
  fi
done
