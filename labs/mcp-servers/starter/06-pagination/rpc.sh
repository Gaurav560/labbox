#!/usr/bin/env bash
# rpc.sh: sends one MCP request of any kind and prints every message that comes back, as raw JSON, one message a line.
#   bash rpc.sh METHOD 'PARAMS_JSON'       for example:
#   bash rpc.sh tools/list
#   bash rpc.sh resources/read '{"uri":"opsdesk://oncall-policy"}'
# wire.sh prints only the text of a tool's answer; this one shows everything a client receives. Pipe it into jq to pick
# out a part:
#   bash rpc.sh tools/list | jq -r '.result.tools[].name'
# Every run opens a session of its own and ends it. MCP_URL chooses the server (default http://localhost:8080/mcp).
set -u
URL=${MCP_URL:-http://localhost:8080/mcp}
VERSION=2025-11-25
HEADERS=(-H "Content-Type: application/json" -H "Accept: application/json, text/event-stream")
METHOD=${1:?usage: bash rpc.sh METHOD 'PARAMS_JSON'}
PARAMS=${2:-'{}'}
REQUEST=$(jq -cn --arg m "$METHOD" --argjson p "$PARAMS" '{jsonrpc: "2.0", id: 2, method: $m, params: $p}' 2> /dev/null) \
  || { echo "error: the parameters are not valid JSON: $PARAMS" >&2; exit 1; }

# 1. The handshake: initialize, keep the session id the server gives, then say "initialized".
INIT=$(jq -cn --arg v "$VERSION" '{jsonrpc: "2.0", id: 1, method: "initialize",
  params: {protocolVersion: $v, capabilities: {}, clientInfo: {name: "rpc.sh", version: "1.0"}}}')
SESSION=$(curl -s -D - -o /dev/null "$URL" "${HEADERS[@]}" -d "$INIT" | tr -d '\r' | sed -n 's/^[Mm][Cc][Pp]-[Ss]ession-[Ii][Dd]: //p')
if [ -z "$SESSION" ]; then
  echo "error: no MCP server answered at $URL. Is Opsdesk running in your first terminal?" >&2
  exit 1
fi
HEADERS+=(-H "Mcp-Session-Id: $SESSION" -H "MCP-Protocol-Version: $VERSION")
curl -s "$URL" "${HEADERS[@]}" -d '{"jsonrpc":"2.0","method":"notifications/initialized"}'

# 2. The request. The answer is plain JSON, or an event stream with one message on each line that starts with "data: ".
curl -sN "$URL" "${HEADERS[@]}" -d "$REQUEST" | sed -un 's/^data: *//p; t; /^{/p'

# 3. The end: the server can forget this session.
curl -s -o /dev/null -X DELETE "$URL" -H "Mcp-Session-Id: $SESSION"
