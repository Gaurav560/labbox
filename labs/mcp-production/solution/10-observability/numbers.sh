#!/usr/bin/env bash
# numbers.sh: Opsdesk's numbers as a table, one line for each tool that was called since Opsdesk started.
#   bash numbers.sh         a tool gets an alert when it had at least 5 calls and more than 20% of them failed
#   bash numbers.sh 50 10   the same with other limits: at least 50 calls, more than 10%
CALLS=${1:-5}; SHARE=${2:-20}
URL=http://localhost:8080/actuator/metrics/mcp.server.operation.duration
get() { curl -sS -H "Authorization: Bearer ${OPSDESK_TOKEN:-}" "$URL?tag=$1" | jq -c 'select(.measurements) | [.measurements[].value]'; }
TOOLS=$(curl -sS -H "Authorization: Bearer ${OPSDESK_TOKEN:-}" "$URL" | jq -r '.availableTags[]? | select(.tag == "gen_ai.tool.name") | .values | sort | .[]')
[ -n "$TOOLS" ] || { echo "No numbers yet: call a tool first, with a fresh OPSDESK_TOKEN." >&2; exit 1; }
printf '%-22s %6s %7s %11s %11s\n' tool calls failed average slowest
for T in $TOOLS; do
  jq -rn --arg tool "$T" --argjson all "$(get "gen_ai.tool.name:$T")" --argjson good "$(get "gen_ai.tool.name:$T&tag=error.type:none" | grep . || echo '[0]')" \
    --argjson calls "$CALLS" --argjson share "$SHARE" '
    ($all[0] | round) as $n | ($n - $good[0] | round) as $failed | (100 * $failed / $n | round) as $percent |
    [$tool, $n, $failed, "\(1000 * $all[1] / $n | round) ms", "\(1000 * $all[2] | round) ms",
     (if $n >= $calls and $percent > $share then "ALERT: \($percent)% of the calls failed" else "" end)] | @tsv'
done | while IFS=$'\t' read -r TOOL ALL FAILED AVERAGE SLOWEST ALERT; do
  printf '%-22s %6s %7s %11s %11s  %s\n' "$TOOL" "$ALL" "$FAILED" "$AVERAGE" "$SLOWEST" "$ALERT"
done | sed 's/ *$//'
