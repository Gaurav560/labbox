#!/usr/bin/env bash
# as.sh: one tool call with the token of the client you name. It says whether the answer is an error, and prints its text.
#   bash as.sh payments-oncall acknowledge_incident '{"id":"INC-2041","engineer":"meera"}'
# The assistant asks for a read token; the engineers (payments-oncall, growth-oncall) ask for read and write.
cd "$(dirname "$0")" || exit 1
[ $# -eq 3 ] || { sed -n '2,4s/^# //p' "$0"; exit 1; }
SCOPE="incidents:read incidents:write"
[ "$1" = assistant ] && SCOPE="incidents:read"
OPSDESK_TOKEN=$(OPSDESK_CLIENT=$1 bash token.sh "$SCOPE") || exit 1
export OPSDESK_TOKEN
export MCP_CAPABILITIES='{"elicitation":{"form":{}}}'  # this client can show a form
bash modern.sh tools/call "$(jq -cn --arg n "$2" --argjson a "$3" '{name:$n,arguments:$a}')" "$2" |
  jq -r 'if .result.content then "isError \(.result.isError // false): \(.result.content[0].text)" else del(.result._meta) end'
