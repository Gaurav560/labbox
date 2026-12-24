#!/usr/bin/env bash
# Hidden checks for the Agent security course. Each chapter's checks are pytest files, run inside a temporary copy of that
# chapter's folder with a stand-in for the model that carries out every instruction it recognises (obedient.py; no network,
# no cost). They print one @@RESULT line per task and never fail the run, so every task gets a result. LABBOX_CHAPTER (set
# by LabBox) limits the run to one chapter.
set -u
W=/check/workspace
T=/check/tests

# chapter id | project folder | tasks
CHAPTERS="
meet-berthdesk|01-meet-berthdesk|trust_map trace_log
direct-injection|02-direct-injection|secret_out_of_prompt decisions_in_code
indirect-injection|03-indirect-injection|email_injection spotlighting
output-handling|04-output-handling|encode_for_html safe_sql
markdown-exfiltration|05-markdown-exfiltration|image_exfil render_sanitizer
lethal-trifecta|06-lethal-trifecta|trifecta_audit split_sessions
toxic-flows|07-toxic-flows|public_leak scoped_policy
least-privilege|08-least-privilege|production_guard bound_approval
self-approval|09-self-approval|config_injection protected_config
quiet-channels|10-quiet-channels|dns_leak egress_allowlist
sandbox-and-secrets|11-sandbox-and-secrets|sandbox_profile secret_proxy
localhost|12-localhost|local_takeover local_auth
memory-poisoning|13-memory-poisoning|memory_attack memory_provenance
rag-poisoning|14-rag-poisoning|poisoned_passage tenant_filter
mcp-tool-poisoning|15-mcp-tool-poisoning|poisoned_tool pinned_tools
mcp-authorization|16-mcp-authorization|audience_check ssrf_guard
supply-chain|17-supply-chain|safe_model_load package_allowlist
ci-bot|18-ci-bot|ci_injection ci_isolation
multi-agent|19-multi-agent|spoofed_message signed_messages
design-patterns|20-design-patterns|plan_then_execute taint_policy
detectors|21-detectors|detector_rate detector_bypass
measuring|22-measuring|asr_matrix before_after
red-team-ci|23-red-team-ci|attack_suite regression_gate
watch-and-respond|24-watch-and-respond|budgets_and_killswitch incident_response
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
