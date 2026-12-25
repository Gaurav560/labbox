#!/usr/bin/env bash
# confirm.sh: a client that can show a form. It calls rollback_deploy, prints Opsdesk's question, and calls again with the
# answer that you chose. In between, only this client knows that there was a question.
#   bash confirm.sh yes STOREFRONT "INC-2036 slow shop pages"
# The answers: yes (accept, box ticked), unticked (accept, box empty), no (decline), close (the form was closed).
cd "$(dirname "$0")" || exit 1
case "${1:-}" in
  yes) A='{"action":"accept","content":{"confirm":true}}' ;;
  unticked) A='{"action":"accept","content":{"confirm":false}}' ;;
  no) A='{"action":"decline"}' ;;
  close) A='{"action":"cancel"}' ;;
  *) sed -n '2,5s/^# *//p' "$0"; exit 1 ;;
esac
export MCP_CAPABILITIES='{"elicitation":{"form":{}}}'
call() { bash modern.sh tools/call "$1" rollback_deploy | grep '^{'; }
show() { jq -r 'if .error then "Opsdesk: error \(.error.code): \(.error.message)" else "Opsdesk: \([.result.content[]?.text] | join(" "))" end' <<< "$1"; }

P=$(jq -cn --arg s "${2:-}" --arg r "${3:-}" '{name:"rollback_deploy",arguments:{service:$s,reason:$r}}')
Q=$(call "$P")
[ "$(jq -r '.result.resultType? // empty' <<< "$Q" 2> /dev/null)" = input_required ] || { show "$Q"; exit; }
jq -r '.result.inputRequests[].params | "Opsdesk asks: \(.message)  [ ] \(.requestedSchema.properties | keys | join("  [ ] "))"' <<< "$Q"
echo "You: $1"
show "$(call "$(jq -c --argjson a "$A" --argjson p "$P" '$p + {inputResponses: (.result.inputRequests | map_values($a))}
  + (if .result.requestState then {requestState: .result.requestState} else {} end)' <<< "$Q")")"
