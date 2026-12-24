#!/usr/bin/env bash
# Hidden checks for Evals and observability. Each chapter's checks are pytest files, run inside a temporary copy of that
# chapter's folder, with Ledgerline's replay server answering from the recorded corpus (no network, no cost). They print one
# @@RESULT line per task and never fail the run, so every task gets a result. LABBOX_CHAPTER (set by LabBox) limits the run to one chapter.
set -u
W=/check/workspace
T=/check/tests

# chapter id | project folder | tasks
CHAPTERS="
first-wrong-answer|01-first-wrong-answer|run_questions first_assertions
spans-by-hand|02-spans-by-hand|chat_span tool_spans
collector|03-collector|collector_pipeline version_skew
tokens-and-money|04-tokens-and-money|cost_per_conversation slowest_turns
sessions-and-pii|05-sessions-and-pii|conversation_ids redact_pii
week-of-traffic|06-week-of-traffic|traces_to_dataset review_sample
open-coding|07-open-coding|annotation_screen kappa_with_expert
axial-coding|08-axial-coding|failure_taxonomy transition_matrix
golden-set|09-golden-set|golden_dataset synthetic_messages
assertions|10-assertions|failure_mode_tests fast_and_slow
writing-a-judge|11-writing-a-judge|rate_card_judge pairwise_flips
judging-the-judge|12-judging-the-judge|judge_metrics frozen_test_run
correcting-the-pass-rate|13-correcting-the-pass-rate|rogan_gladen bootstrap_interval
error-bars|14-error-bars|wilson_intervals paired_comparison
retrieval-metrics|15-retrieval-metrics|retrieval_scores chunking_compare
faithfulness|16-faithfulness|faithfulness_score faithful_but_wrong
tool-calls|17-tool-calls|tool_call_match end_state
every-time|18-every-time|repeated_trials pass_hat_k
conversations|19-conversations|next_turn_replay simulated_trader
the-gate|20-the-gate|regression_gate idempotent_fix
live-traffic|21-live-traffic|online_judge review_queue
dashboards|22-dashboards|span_metrics alert_rules
feedback-and-ab|23-feedback-and-ab|thumbs_feedback ab_split
injection-evals|24-injection-evals|injection_canaries attack_success
guardrails|25-guardrails|pii_guardrail over_refusal
release-review|26-release-review|release_report ship_or_hold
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
  (cd "$W/$dir" && tar --exclude=__pycache__ --exclude=.venv -cf - .) | (cd "$work" && tar -xf -)
  mkdir -p "$work/_checks"
  cp "$T/common"/*.py "$work/_checks/" && cp -r "$T/$chapter"/. "$work/_checks/"
  printf '[pytest]\n' > "$work/_checks/pytest.ini" # the checks never run with the learner's own pytest.ini (chapter 10)
  log=/tmp/check/$chapter.log
  (cd "$work" && timeout -s INT -k 10 200 python3 -m pytest -q -s -p no:cacheprovider --rootdir="$work/_checks" "$work/_checks" > "$log" 2>&1)
  code=$?
  results=$(grep -o '@@RESULT .*' "$log")
  printf '%s\n' "$results" | grep -v '^$'
  missing=""
  for t in $tasks; do printf '%s' "$results" | grep -q "\"task\": \"$t\"" || missing="$missing $t"; done
  if [ -n "$missing" ]; then
    why=$(grep -m1 -E "^E +[A-Za-z]+Error|SyntaxError|IndentationError|ModuleNotFoundError" "$log" | sed -E 's/^E +//' | cut -c1-220)
    why="the checks could not run your code: ${why:-see Output}."
    if [ "$code" = 124 ] || [ "$code" = 137 ]; then # stopped by timeout: pytest then says in which line it was
      line=$(grep -E "^[^ ]+\.py:[0-9]+: KeyboardInterrupt" "$log" | grep -vE "_checks/|/usr/" | head -1 | sed -E 's/^(.*\/)?([^/]+):([0-9]+): .*/ It was in \2, line \3./')
      why="your code did not come to an end within 200 seconds, so the check stopped it.$line Look for a loop that never ends."
    fi
    fail_all "$missing" "$why"
    echo "---- $chapter: the last lines ----"; tail -20 "$log"
  fi
done
