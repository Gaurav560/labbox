#!/usr/bin/env bash
# modern.sh: one 2026-07-28 request, with curl and jq. No session: every request carries the protocol version and the
# client's details in _meta, and the Mcp-Method, MCP-Protocol-Version (and Mcp-Name) headers.
#   bash modern.sh server/discover
#   bash modern.sh tools/list
#   bash modern.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}' search_incidents
#   bash modern.sh resources/read '{"uri":"opsdesk://runbooks/checkout"}' opsdesk://runbooks/checkout
# The third argument is the Mcp-Name header: the tool, prompt or resource URI the request is about.
# MCP_CAPABILITIES sets the client capabilities this request declares, for example '{"elicitation":{"form":{}}}'.
# It prints the JSON answer. When the answer is not 200 it shows the status line too, and the headers WWW-Authenticate and Retry-After.
M=$1; P=${2:-'{}'}; N=${3:-}
URL=${MCP_URL:-http://localhost:8080/mcp}
CAPS=${MCP_CAPABILITIES:-'{}'}
META=$(jq -cn --argjson caps "$CAPS" '{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"modern.sh","version":"1"},"io.modelcontextprotocol/clientCapabilities":$caps}')
BODY=$(jq -cn --arg m "$M" --argjson p "$P" --argjson meta "$META" '{jsonrpc:"2.0",id:1,method:$m,params:($p + {_meta:(($p._meta // {}) + $meta)})}')
H=(-H "Authorization: Bearer ${OPSDESK_TOKEN:-}" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -H "MCP-Protocol-Version: 2026-07-28" -H "Mcp-Method: $M")
[ -n "$N" ] && H+=(-H "Mcp-Name: $N")
HEAD=$(mktemp); trap 'rm -f "$HEAD"' EXIT
OUT=$(curl -sS -D "$HEAD" "$URL" "${H[@]}" -d "$BODY") || exit 1
grep -q '^HTTP[^ ]* 200' "$HEAD" || grep -iE '^(HTTP|WWW-Authenticate|Retry-After)' "$HEAD" | tr -d '\r' >&2
printf '%s\n' "$OUT" | sed -n 's/^data: //; /^{/p' | jq -c .
