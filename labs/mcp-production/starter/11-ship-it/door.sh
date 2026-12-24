#!/usr/bin/env bash
# door.sh: calls Opsdesk through the platform's door, under its public name. Start platform.sh first.
#   bash door.sh modern.sh server/discover     one of the other scripts, sent there
#   bash door.sh 5000                          5,000 searches, 20 at the same time: how often did each status come back?
DIR=/tmp/opsdesk-platform
[ -f "$DIR/door.pem" ] || { echo "Start the platform first: bash platform.sh" >&2; exit 1; }
# No DNS knows the name, and no computer trusts the lab's certificate. This note tells curl where the name is, and what to trust.
printf 'resolve = "opsdesk.kaveri.cloud:443:127.0.0.1"\ncacert = "%s/door.pem"\n' "$DIR" > "$DIR/.curlrc"
export CURL_HOME=$DIR MCP_URL=https://opsdesk.kaveri.cloud/mcp
[[ "${1:-}" =~ ^[0-9]+$ ]] || exec bash "$@"
BODY='{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"search_incidents","arguments":{"service":"CHECKOUT"},"_meta":{
  "io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"door.sh","version":"1"},"io.modelcontextprotocol/clientCapabilities":{}}}}'
curl -s -Z --parallel-max 20 -o /dev/null -w '%{http_code}\n' "$MCP_URL?call=[1-$1]" -d "$BODY" -H "Authorization: Bearer ${OPSDESK_TOKEN:-}" \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -H "MCP-Protocol-Version: 2026-07-28" \
  -H "Mcp-Method: tools/call" -H "Mcp-Name: search_incidents" | sort | uniq -c
