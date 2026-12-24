#!/usr/bin/env bash
# wire.sh: an MCP client in curl and jq, so you can see the protocol with nothing in between.
#   bash wire.sh TOOL 'ARGUMENTS_JSON'     calls one tool and prints its text, for example:
#   bash wire.sh search_incidents '{"service":"checkout"}'
#   bash wire.sh --end                     ends the saved session
# MCP_URL chooses the server (default http://localhost:8080/mcp). The session id is kept in .session between runs.
set -u
URL=${MCP_URL:-http://localhost:8080/mcp}
VERSION=2025-11-25
HEADERS=(-H "Content-Type: application/json" -H "Accept: application/json, text/event-stream")

# post BODY [SESSION]: sends one JSON-RPC message (with the session headers when a session is given). Prints the
# response body, then one last line with the HTTP status code.
post() {
  local session=()
  [ -n "${2:-}" ] && session=(-H "Mcp-Session-Id: $2" -H "MCP-Protocol-Version: $VERSION")
  curl -s -w '\n%{http_code}' "$URL" "${HEADERS[@]}" "${session[@]}" -d "$1"
}

# json_of: the JSON-RPC message in a response body, whether the server answered with plain JSON or with an event
# stream (lines like "data: {...}").
json_of() {
  sed -n 's/^data: //p; /^{/p' | head -1
}

# new_session: starts a session and prints its id.
new_session() {
  local init id
  init=$(jq -cn --arg v "$VERSION" \
    '{jsonrpc: "2.0", id: 1, method: "initialize",
      params: {protocolVersion: $v, capabilities: {}, clientInfo: {name: "wire.sh", version: "1.0"}}}')
  id=$(curl -s -D - -o /dev/null "$URL" "${HEADERS[@]}" -d "$init" | tr -d '\r' | sed -n 's/^[Mm][Cc][Pp]-[Ss]ession-[Ii][Dd]: //p')
  if [ -z "$id" ]; then
    echo "error: $URL opened no session. Is Opsdesk running? From chapter 12 on it has no sessions: use modern.sh." >&2
    exit 1
  fi
  post '{"jsonrpc":"2.0","method":"notifications/initialized"}' "$id" > /dev/null
  echo "$id"
}

# show MESSAGE: prints a tools/call answer: the text of the result, or "error CODE: MESSAGE" for a JSON-RPC error.
show() {
  if jq -e '.error' <<< "$1" > /dev/null 2>&1; then
    echo "error $(jq -r '.error.code' <<< "$1"): $(jq -r '.error.message' <<< "$1")"
    exit 1
  fi
  jq -r '.result.content[] | select(.type == "text") | .text' <<< "$1"
  if jq -e '.result.isError == true' <<< "$1" > /dev/null; then
    exit 1
  fi
}

if [ "${1:-}" = "--end" ]; then
  if [ -f .session ]; then
    curl -s -o /dev/null -X DELETE "$URL" -H "Mcp-Session-Id: $(cat .session)"
    rm -f .session
  fi
  echo "session ended"
  exit 0
fi

TOOL=${1:?usage: bash wire.sh TOOL 'ARGUMENTS_JSON'}
REQUEST=$(jq -cn --arg name "$TOOL" --argjson args "${2:-{\}}" \
  '{jsonrpc: "2.0", id: 2, method: "tools/call", params: {name: $name, arguments: $args}}')

SESSION=$(cat .session 2> /dev/null)
if [ -z "$SESSION" ]; then
  SESSION=$(new_session) || exit 1
  echo "$SESSION" > .session
fi
OUT=$(post "$REQUEST" "$SESSION")
if [ "$(tail -1 <<< "$OUT")" = 404 ]; then  # the server no longer knows this session: start a new one, once
  SESSION=$(new_session) || exit 1
  echo "$SESSION" > .session
  OUT=$(post "$REQUEST" "$SESSION")
fi
show "$(sed '$d' <<< "$OUT" | json_of)"
