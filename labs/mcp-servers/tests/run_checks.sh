#!/usr/bin/env bash
# Hidden checks for Build MCP servers with Spring AI. Each chapter's checks are JUnit tests (with a real MCP client, and a fake OpenAI server where a model is needed) copied into a temporary
# copy of that chapter's project and run offline with Maven. They print one @@RESULT line per task and
# never fail the build, so every task gets a result. A project that does not compile, or an app that does
# not start, fails only that chapter's tasks. LABBOX_CHAPTER (set by LabBox) limits the run to one chapter.
set -u
W=/check/workspace
# Opsdesk reads its request-state key from the environment (a lab-only value, as in the lab machine).
export OPSDESK_STATE_SECRET=check-only-request-state-key-5d2e8a90b1c34f77
# From chapter 13, its API key too.
export OPSDESK_API_KEY=check-only-opsdesk-api-key-7a19c3e5f0b24d88
T=/check/tests

# chapter id | project folder | tasks
CHAPTERS="
on-the-wire|01-on-the-wire|server_on first_tool
structured-results|02-structured-results|output_schema optional_fields
tool-errors|03-tool-errors|helpful_errors close_matches
honest-writes|04-honest-writes|idempotent_ack destructive_rollback
prompts|05-prompts|postmortem_prompt completions
pagination|06-pagination|cursor_pages token_budget
elicitation|07-elicitation|confirm_rollback url_approval
deprecated|08-deprecated|summarise_logs no_roots
stdio|09-stdio|clean_stdout host_config
client|10-client|client_filter assistant_answer
testing|11-testing|own_tests bug_caught
stateless|12-stateless|modern_on discovery_cache modern_rollback
lock-the-door|13-lock-the-door|origin_check api_key
whole-team|14-whole-team|secure_client cite_sources
"

fail_all() { # tasks message
  local m; m=$(printf '%s' "$2" | sed 's/\\/\\\\/g; s/"/\\"/g' | tr '\n' ' ')
  for t in $1; do echo "@@RESULT {\"task\": \"$t\", \"passed\": false, \"message\": \"Not yet: $m\"}"; done
}

result() { # task passed message
  local m; m=$(printf '%s' "$3" | sed 's/\\/\\\\/g; s/"/\\"/g' | tr '\n' ' ')
  echo "@@RESULT {\"task\": \"$1\", \"passed\": $2, \"message\": \"$m\"}"
}

# The first compile error in words: the file, the place, and for "cannot find symbol" also which one.
compile_error() { # log
  local line sym
  line=$(grep -m1 -E "\[ERROR\] .*\.java:\[[0-9]+" "$1" | sed -E 's/.*\/src\/(main|test)\/java\///; s/^\[ERROR\] //; s/[;. ]+$//')
  case $line in *"cannot find symbol")
    sym=$(grep -m1 -E "^ +symbol: " "$1" | sed -E 's/^ +symbol: +//; s/java\.lang\.//g')
    [ -n "$sym" ] && line="$line: $sym" ;;
  esac
  printf '%s' "$line"
}

# "tests failures" summed over the surefire reports of one Maven run.
counts() {
  local t=0 f=0 x a n
  for x in "$1"/target/surefire-reports/TEST-*.xml; do
    [ -f "$x" ] || continue
    a=$(grep -m1 -o '<testsuite [^>]*' "$x")
    for k in tests failures errors; do
      n=$(printf '%s' "$a" | sed -n "s/.* $k=\"\([0-9]*\)\".*/\1/p"); n=${n:-0}
      if [ "$k" = tests ]; then t=$((t + n)); else f=$((f + n)); fi
    done
  done
  echo "$t $f"
}

# Copies the sources of a planted fault (tests/<chapter>/<folder>) over the matching files of a project.
plant() { # folder work
  local f pkg
  for f in "$1"/*.java; do
    pkg=$(sed -n 's/^package \([a-zA-Z0-9_.]*\);.*/\1/p' "$f" | head -1)
    cp "$f" "$2/src/main/java/$(echo "$pkg" | tr . /)/$(basename "$f")"
  done
}

# "reached failed": how many tests of the last run reached the planted fault (they printed "PLANTED <name>"), and how many of them failed.
reached() { # work name
  awk -v RS='<testcase ' -v mark="PLANTED $2" 'FNR > 1 && index($0, mark) { n++; if ($0 ~ /<(failure|error)[ >]/) bad++ }
    END { print n + 0, bad + 0 }' "$1"/target/surefire-reports/TEST-*.xml
}

# Chapters whose task is to write tests: run the learner's own tests on the correct code, then with the faults of
# tests/<chapter>/bug2 (each must be noticed by a test that reaches it) and their other half, then with the fault of tests/<chapter>/bug.
own_tests() { # chapter work tasks
  local chapter=$1 work=$2 tasks=$3 log=/tmp/check/$1.log MIN_TESTS TASK_TESTS TASK_BUG PASS_TESTS PASS_BUG MISS_BUG PLANTED= LEFT_OVER=
  # shellcheck disable=SC1090
  . "$T/$chapter/own.env"
  (cd "$work" && MAVEN_OPTS="-Xmx256m" mvn -o -q -B test -DargLine="-Xmx384m" -Dspring.main.banner-mode=off > "$log" 2>&1)
  if grep -q "COMPILATION ERROR" "$log"; then
    why=$(compile_error "$log")
    fail_all "$tasks" "the project does not compile: ${why:-see Output}."; tail -25 "$log"; return
  fi
  read -r n bad <<< "$(counts "$work")"
  if [ "$n" -lt "$MIN_TESTS" ]; then
    fail_all "$tasks" "found $n test(s) in src/test/java; write at least $MIN_TESTS."; return
  fi
  if [ "$bad" -gt 0 ]; then
    which=$(grep -m1 -oE "[A-Za-z0-9_]+\.[A-Za-z0-9_]+(\([^)]*\))? -- Time elapsed.*<<< (FAILURE|ERROR)" "$log" | sed 's/ -- .*//')
    if [ -n "$LEFT_OVER" ] && left_over "$work"; then
      result "$TASK_TESTS" false "Not yet: $LEFT_OVER"
    else
      result "$TASK_TESTS" false "Not yet: on the correct code, $bad of your $n tests failed${which:+ (first: $which)}. A test must pass when the code is right; see the Output for what it expected."
    fi
    result "$TASK_BUG" false "Not yet: first make your tests pass on the correct code."
    tail -40 "$log"; return
  fi
  [ "$n" = 1 ] && word=test || word=tests
  local why= name ran failed note
  if [ -n "$PLANTED" ]; then
    rm -rf "$work.bug2"; cp -r "$work" "$work.bug2"; rm -rf "$work.bug2/target/surefire-reports"
    plant "$T/$chapter/bug2" "$work.bug2"
    (cd "$work.bug2" && MAVEN_OPTS="-Xmx256m" mvn -o -q -B test -DargLine="-Xmx384m" -Dspring.main.banner-mode=off > "$log.bug2" 2>&1)
    # A project whose own code was changed so much that the planted files do not compile is not judged on them.
    grep -q "COMPILATION ERROR" "$log.bug2" && PLANTED=""
    for name in $PLANTED; do
      read -r ran failed <<< "$(reached "$work.bug2" "$name")"
      if [ "$ran" = 0 ]; then note=NONE_$name; why="$why${why:+ Also:} ${!note}"
      elif [ "$failed" = 0 ]; then note=BLIND_$name; why="$why${why:+ Also:} ${!note}"; fi
    done
  fi
  # Then the other half of each promise is broken (other_half in own.env): in the same places, and in one label. A label prints
  # nothing, so a test that failed there without having reached another fault has noticed it.
  if [ -z "$why" ] && [ -n "$PLANTED" ]; then
    other_half "$work.bug2"; rm -rf "$work.bug2/target/surefire-reports"
    (cd "$work.bug2" && MAVEN_OPTS="-Xmx256m" mvn -o -q -B test -DargLine="-Xmx384m" -Dspring.main.banner-mode=off > "$log.half" 2>&1)
    for name in $PLANTED; do
      read -r ran failed <<< "$(reached "$work.bug2" "$name")"
      if [ "$ran" -gt 0 ] && [ "$failed" = 0 ]; then note=HALF_$name; why="$why${why:+ Also:} ${!note}"; fi
    done
    failed=$(awk -v RS='<testcase ' 'FNR > 1 && !index($0, "PLANTED ") && /<(failure|error)[ >]/ { n++ } END { print n + 0 }' "$work.bug2"/target/surefire-reports/TEST-*.xml)
    [ "$failed" = 0 ] && why="$why${why:+ Also:} $HALF_label"
  fi
  if [ -n "$why" ]; then
    result "$TASK_TESTS" false "Not yet:$why"
  else
    result "$TASK_TESTS" true "$n $word. $PASS_TESTS"
  fi
  rm -rf "$work.own"; cp -r "$work" "$work.own"
  plant "$T/$chapter/bug" "$work"
  rm -rf "$work/target/surefire-reports"
  (cd "$work" && MAVEN_OPTS="-Xmx256m" mvn -o -q -B test -DargLine="-Xmx384m" -Dspring.main.banner-mode=off > "$log.bug" 2>&1)
  if grep -q "COMPILATION ERROR" "$log.bug"; then
    # Our broken file does not fit the project (the learner changed more, or began it before a release): the same fault, in their file.
    work=$work.own; own_bug "$work"; rm -rf "$work/target/surefire-reports"
    (cd "$work" && MAVEN_OPTS="-Xmx256m" mvn -o -q -B test -DargLine="-Xmx384m" -Dspring.main.banner-mode=off > "$log.bug" 2>&1)
  fi
  read -r n bad <<< "$(counts "$work")"
  if [ "$bad" -gt 0 ]; then result "$TASK_BUG" true "$PASS_BUG"; else result "$TASK_BUG" false "Not yet: $MISS_BUG"; fi
}

echo "$CHAPTERS" | while IFS='|' read -r chapter dir tasks; do
  [ -z "$chapter" ] && continue
  [ -n "${LABBOX_CHAPTER:-}" ] && [ "$LABBOX_CHAPTER" != "$chapter" ] && continue
  if [ ! -f "$W/$dir/pom.xml" ]; then fail_all "$tasks" "the project folder $dir is missing from your workspace."; continue; fi
  work=/tmp/check/$chapter
  rm -rf "$work"; mkdir -p "$work"
  (cd "$W/$dir" && tar --exclude=./target --exclude=./opsdesk/target --exclude='./[0-9][0-9]-*' -cf - .) | (cd "$work" && tar -xf -)
  # A chapter may need its project built first (prepare.sh: a jar the check starts).
  if [ -f "$T/$chapter/prepare.sh" ]; then (cd "$work" && bash "$T/$chapter/prepare.sh"); fi
  if [ -f "$T/$chapter/own.env" ]; then own_tests "$chapter" "$work" "$tasks"; continue; fi
  # The checks go into the package of the learner's @SpringBootApplication class, so Spring finds it.
  main=$(grep -rl --include=*.java "@SpringBootApplication" "$work/src/main/java" 2>/dev/null | head -1)
  if [ -z "$main" ]; then fail_all "$tasks" "no class with @SpringBootApplication was found in $dir/src/main/java."; continue; fi
  pkg=$(sed -n 's/^package \([a-zA-Z0-9_.]*\);.*/\1/p' "$main" | head -1)
  dest="$work/src/test/java/$(echo "$pkg" | tr . /)/check"
  mkdir -p "$dest"
  for f in "$T/common"/*.java "$T/$chapter"/*.java; do
    sed "s/^package com\.opsdesk\.check;/package $pkg.check;/" "$f" > "$dest/$(basename "$f")"
  done
  log=/tmp/check/$chapter.log
  (cd "$work" && MAVEN_OPTS="-Xmx256m" mvn -o -q -B test -Dsurefire.failIfNoSpecifiedTests=false \
      -Dtest="**/check/*Check" -DargLine="-Xmx384m" -Dspring.main.banner-mode=off > "$log" 2>&1)
  results=$(grep -o '@@RESULT .*' "$log")
  printf '%s\n' "$results" | grep -v '^$'
  missing=""
  for t in $tasks; do printf '%s' "$results" | grep -q "\"task\": \"$t\"" || missing="$missing $t"; done
  if [ -n "$missing" ]; then
    if grep -q "COMPILATION ERROR" "$log"; then
      why=$(compile_error "$log")
      fail_all "$missing" "the project does not compile: ${why:-see Output}."
    else
      # The deepest "Caused by" is the real reason; drop its exception class name so it reads plainly.
      why=$(grep -E "^Caused by: " "$log" | tail -1 | sed -E 's/^Caused by: [A-Za-z0-9_.$]+: //' | cut -c1-220)
      [ -n "$why" ] || why=$(grep -m1 -E "Application run failed|APPLICATION FAILED TO START" -A2 "$log" | grep -m1 -vE "^\s*$" | cut -c1-220)
      # Spring AI's own words end with an example that would let every tool through, so say it in ours.
      case "$why" in
        "A McpToolFilter bean is defined, but"*) why="ReadOnlyTools still makes an McpToolFilter, the filter type for connections of the older protocol. On a MODERN connection it would filter nothing, so Spring AI does not start. Keep your rule, and give it to the filter type for MODERN connections, McpModernToolFilter" ;;
      esac
      fail_all "$missing" "the app did not start in the check: ${why:-see Output}."
    fi
    echo "---- $chapter: the last lines of the build ----"; tail -25 "$log"
  fi
done
