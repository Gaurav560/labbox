#!/usr/bin/env bash
# door.sh: knocks on Opsdesk's door. It sends one correct server/discover request with the extra headers you give, and prints
# the HTTP status and, when Opsdesk refuses, the reason.
#   bash door.sh
#   bash door.sh "Origin: https://ops.kaveri.cloud"
#   bash door.sh "Host: evil.example:8080"
# Like modern.sh, it sends the API key of your lab machine. OPSDESK_API_KEY=wrong bash door.sh knocks with another key, and
# OPSDESK_API_KEY= bash door.sh with none.
BODY='{"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"door.sh","version":"1"},"io.modelcontextprotocol/clientCapabilities":{}}}}'
H=(-H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -H "MCP-Protocol-Version: 2026-07-28" -H "Mcp-Method: server/discover")
[ -n "$OPSDESK_API_KEY" ] && H+=(-H "Authorization: Bearer $OPSDESK_API_KEY")
for HEADER in "$@"; do H+=(-H "$HEADER"); done
ANSWER=$(curl -sS -i "${MCP_URL:-http://localhost:8080/mcp}" "${H[@]}" -d "$BODY" | tr -d '\r')
STATUS=$(sed -n '1s/^[^ ]* \([0-9]*\).*/\1/p' <<< "$ANSWER")
[ -n "$STATUS" ] || exit 1
echo "HTTP $STATUS"
if [ "$STATUS" != 200 ]; then
  grep -i '^WWW-Authenticate:' <<< "$ANSWER"
  sed '1,/^$/d' <<< "$ANSWER"
fi
