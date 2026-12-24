#!/usr/bin/env bash
# listen.sh: opens a subscriptions/listen stream (2026-07-28) and prints each message as it arrives. Ctrl+C ends it.
#   bash listen.sh '{"toolsListChanged":true}'
#   bash listen.sh '{"resourceSubscriptions":["opsdesk://status/checkout"]}'
URL=${MCP_URL:-http://localhost:8080/mcp}
BODY=$(jq -cn --argjson n "$1" '{jsonrpc:"2.0",id:7,method:"subscriptions/listen",params:{notifications:$n,_meta:{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"listen.sh","version":"1"},"io.modelcontextprotocol/clientCapabilities":{}}}}')
curl -sS -N -w '%{stderr}(the stream has ended: HTTP %{http_code})\n' "$URL" -H "Authorization: Bearer ${OPSDESK_TOKEN:-${OPSDESK_API_KEY:-}}" \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -H "MCP-Protocol-Version: 2026-07-28" -H "Mcp-Method: subscriptions/listen" -d "$BODY" |
  while IFS= read -r line; do case "$line" in data:*) echo "${line#data: }";; {*) echo "$line";; esac; done
