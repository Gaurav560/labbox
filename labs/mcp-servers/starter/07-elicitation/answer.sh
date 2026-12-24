#!/usr/bin/env bash
# answer.sh: an MCP client that can be asked questions. It tells Opsdesk that it supports elicitation, calls one tool,
# and answers every question Opsdesk asks the way you chose. It prints the conversation as it happens: "<-" is a message
# from Opsdesk, "->" is the answer that goes back.
#   bash answer.sh ANSWER TOOL 'ARGUMENTS_JSON'       for example:
#   bash answer.sh decline rollback_deploy '{"service":"STOREFRONT","reason":"INC-2036 slow shop pages"}'
# ANSWER is what the engineer does with the question:
#   accept     fills in the form with confirm ticked (for an address: opens the page)
#   unticked   sends the form, but without ticking confirm
#   decline    says no
#   cancel     closes the question without choosing
#   silence    does not answer at all: Opsdesk waits until its own clock runs out
#   approve    like accept, and then somebody presses Approve on the page that Opsdesk sent
# MCP_URL chooses the server (default http://localhost:8080/mcp).
set -u
URL=${MCP_URL:-http://localhost:8080/mcp}
VERSION=2025-11-25
HEADERS=(-H "Content-Type: application/json" -H "Accept: application/json, text/event-stream")
ANSWER=${1:?usage: bash answer.sh ANSWER TOOL 'ARGUMENTS_JSON'}
TOOL=${2:?usage: bash answer.sh ANSWER TOOL 'ARGUMENTS_JSON'}
ARGS=${3:-'{}'}
case $ANSWER in
  accept | unticked | decline | cancel | silence | approve) ;;
  *) echo "error: the answer must be accept, unticked, decline, cancel, silence or approve; you wrote $ANSWER" >&2; exit 1 ;;
esac
CALL=$(jq -cn --arg t "$TOOL" --argjson a "$ARGS" \
  '{jsonrpc: "2.0", id: 2, method: "tools/call", params: {name: $t, arguments: $a}}' 2> /dev/null) \
  || { echo "error: the arguments are not valid JSON: $ARGS" >&2; exit 1; }

# messages: the JSON-RPC messages of an answer, one a line, whether it came as plain JSON or as an event stream.
messages() { sed -un 's/^data: *//p; t; /^{/p'; }

# 1. The handshake. The capabilities say what this client can do for the server: show a form, and open a web page.
INIT=$(jq -cn --arg v "$VERSION" '{jsonrpc: "2.0", id: 1, method: "initialize",
  params: {protocolVersion: $v, capabilities: {elicitation: {form: {}, url: {}}}, clientInfo: {name: "answer.sh", version: "1.0"}}}')
SESSION=$(curl -s -D - -o /dev/null "$URL" "${HEADERS[@]}" -d "$INIT" | tr -d '\r' | sed -n 's/^[Mm][Cc][Pp]-[Ss]ession-[Ii][Dd]: //p')
if [ -z "$SESSION" ]; then
  echo "error: no MCP server answered at $URL. Is Opsdesk running in your first terminal?" >&2
  exit 1
fi
HEADERS+=(-H "Mcp-Session-Id: $SESSION" -H "MCP-Protocol-Version: $VERSION")
curl -s "$URL" "${HEADERS[@]}" -d '{"jsonrpc":"2.0","method":"notifications/initialized"}'

# 2. Call the tool and read the stream. Each question gets its answer as a new POST, with the question's id.
PAGE=
while IFS= read -r message; do
  echo "<- $message"
  [ "$(jq -r '.method // empty' <<< "$message")" = "elicitation/create" ] || continue
  [ "$(jq -r '.params.mode // empty' <<< "$message")" = url ] && PAGE=$(jq -r '.params.url' <<< "$message")
  if [ "$ANSWER" = silence ]; then echo "   (nobody answers)"; continue; fi
  reply=$(jq -c --arg answer "$ANSWER" '{jsonrpc: "2.0", id: .id, result: (
      if $answer == "decline" or $answer == "cancel" then {action: $answer}
      elif .params.mode == "url" then {action: "accept"}
      else {action: "accept", content: {confirm: ($answer != "unticked")}} end)}' <<< "$message")
  echo "-> $reply"
  curl -s -o /dev/null "$URL" "${HEADERS[@]}" -d "$reply"
done < <(curl -sN "$URL" "${HEADERS[@]}" -d "$CALL" | messages)

# 3. approve: listen on the session's own stream (a GET), press the button on the page as the change manager would, and
# print what Opsdesk then tells this client.
if [ "$ANSWER" = approve ] && [ -n "$PAGE" ]; then
  curl -sN --max-time 4 "$URL" "${HEADERS[@]}" -X GET | messages | sed -u 's/^/<- /' &
  sleep 1
  echo "   (the change manager presses Approve on $PAGE)"
  curl -s -o /dev/null -X POST "$PAGE/approve"
  wait
fi
