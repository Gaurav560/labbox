#!/usr/bin/env bash
# Hidden checks for the Forward Deployed Engineer course. Each chapter's checks are pytest files, run inside a temporary copy of that
# chapter's folder with a fake OpenAI server (no network, no cost). They print one @@RESULT line per task and never
# fail the run, so every task gets a result. LABBOX_CHAPTER (set by LabBox) limits the run to one chapter.
set -u
W=/check/workspace
T=/check/tests

# chapter id | project folder | tasks
CHAPTERS="
the-role|01-the-role|baseline_days adjuster_hours
discovery|02-discovery|classify_email costliest_kind
scoping|03-scoping|pilot_slice measurable_goal
messy-data|04-messy-data|parse_amount clean_export
customer-database|05-customer-database|policy_for_claim lapsed_claims
legacy-system|06-legacy-system|fetch_policy retry_busy
data-contract|07-data-contract|claim_model contract_report
first-call|08-first-call|ask_model call_cost
extraction|09-extraction|extract_claim safe_extract
policy-lookup|10-policy-lookup|find_clauses cited_answer
tools|11-tools|policy_tool tool_loop
mcp-server|12-mcp-server|mcp_tools tool_errors
day-five-demo|13-day-five-demo|triage_endpoint input_guard
golden-set|14-golden-set|field_match stratified
evals|15-evals|eval_report regression_gate
failure-analysis|16-failure-analysis|classify_failure fix_fields
privacy|17-privacy|redact_pii instruction_guard
reliability|18-reliability|pacer cache
human-review|19-human-review|shadow_report go_live_check replay_week
monitoring|20-monitoring|daily_metrics drift_alerts
handover|21-handover|settings_from_env smoke_test
second-customer|22-second-customer|from_konkan customer_rules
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
  cp "$T/common"/*.py "$T/$chapter"/*.py "$work/_checks/"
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
