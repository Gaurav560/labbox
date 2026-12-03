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
  # TODO (task wire_script): send initialize (protocolVersion $VERSION, empty capabilities, clientInfo name wire.sh),
  # TODO (task wire_script): read the Mcp-Session-Id response header (curl -D - prints headers), send the
  # TODO (task wire_script): notifications/initialized message with that session (post), and print the session id
  :
}

# show MESSAGE: prints a tools/call answer: the text of the result, or "error CODE: MESSAGE" for a JSON-RPC error.
show() {
  # TODO (task wire_script): when the message has an error, print "error <code>: <message>" and exit 1; otherwise
  # TODO (task wire_script): print the text of every content item of type text (jq), and exit 1 if isError is true
  :
}

if [ "${1:-}" = "--end" ]; then
  # TODO (task session_reuse): send DELETE to $URL with the saved session id, remove .session, say so
  exit 0
fi

TOOL=${1:?usage: bash wire.sh TOOL 'ARGUMENTS_JSON'}
REQUEST=$(jq -cn --arg name "$TOOL" --argjson args "${2:-{\}}" \
  '{jsonrpc: "2.0", id: 2, method: "tools/call", params: {name: $name, arguments: $args}}')

# TODO (task session_reuse): reuse the session saved in .session, and save a new one there; when the server answers
# TODO (task session_reuse): 404 (it no longer knows the session), start a new session and send the request once more
SESSION=$(new_session)
OUT=$(post "$REQUEST" "$SESSION")
show "$(sed '$d' <<< "$OUT" | json_of)"
