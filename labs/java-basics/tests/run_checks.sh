#!/usr/bin/env bash
# Hidden checks for Java from zero. LABBOX_CHAPTER (set by LabBox) names the chapter to check; without it every chapter runs.
# Each check in tests/java is one program. It compiles the learner's file for each task by itself, so a file that does
# not compile, crashes or never ends takes down its own task and nothing else (see tests/java/L.java).
set -u
W=/check/workspace
J=/check/tests/java
QUICK="-XX:TieredStopAtLevel=1 -XX:+UseSerialGC -Xshare:auto"  # short programs start about 40% faster this way

# chapter id | learner folder | check class | tasks
CHAPTERS="
first-program|01-first-program|CheckFirst|hello_shelf fix_first_errors
01-methods|02-methods|CheckGreeter|greet longest_word
02-variables-and-types|03-variables-and-types|CheckTypes|percent format_rupees
03-decisions|04-decisions|CheckDecisions|grade leap_year
04-loops|05-loops|CheckLoops|sum_to count_vowels
finding-bugs|06-finding-bugs|CheckFines|fix_total_fines fix_can_borrow
05-strings|07-strings|CheckWords|count_words clean_name
06-arrays|08-arrays|CheckArrays|array_max reversed
07-classes-and-objects|09-classes-and-objects|CheckObjects|bank_account point_distance
08-interfaces|10-interfaces|CheckShapes|areas total_area
09-collections|11-collections|CheckCollections|top_n word_counts visitors
generics-records-enums|12-generics-records-enums|CheckModern|loan_record genre_enum
10-exceptions|13-exceptions|CheckErrors|parse_age safe_sum
11-lambdas-and-streams|14-lambdas-and-streams|CheckStreams|passing sort_by_length
sorted-maps|15-sorted-maps|CheckRanking|loans_per_title most_borrowed
12-files-and-cli|16-files-and-cli|CheckFiles|read_totals summary_cli
packages-and-maven|17-packages-and-maven|CheckMaven|package_catalog runnable_jar
testing|18-testing|CheckTesting|test_late_fee fix_renewal
13-capstone|19-capstone|CheckCapstone|fix_book monthly_report
"

fail_all() { # tasks message
  for t in $1; do echo "@@RESULT {\"task\": \"$t\", \"passed\": false, \"message\": \"Not yet: $2\"}"; done
}

echo "$CHAPTERS" | while IFS='|' read -r chapter dir check tasks; do
  [ -z "$chapter" ] && continue
  if [ -n "${LABBOX_CHAPTER:-}" ] && [ "$chapter" != "$LABBOX_CHAPTER" ]; then continue; fi
  if [ ! -d "$W/$dir" ]; then
    fail_all "$tasks" "the folder $dir/ of this chapter is not in your workspace. Open the chapter again, or use Reset to get its files back."
    continue
  fi
  left=$tasks
  while [ -n "$left" ]; do
    # shellcheck disable=SC2086  (lists of options and of tasks)
    timeout 180 java $QUICK "$J/$check.java" "$W/$dir" $left </dev/null 2>&1 | tee /tmp/check.out
    # A program that was ended early (System.exit in the learner's code) reports its own task; the others run again.
    next=""
    # The mark may stand anywhere in a line: what a learner prints can leave a line open in front of it.
    for t in $left; do grep -q "@@RESULT {\"task\": \"$t\"" /tmp/check.out || next="${next:+$next }$t"; done
    if [ "$next" = "$left" ]; then
      fail_all "$left" "the check stopped before it could look at this task. Press Check again; if it stays, the reason is in Output."
      break
    fi
    left=$next
  done
done
