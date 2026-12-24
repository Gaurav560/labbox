#!/usr/bin/env bash
# modern.sh: one 2026-07-28 request, with curl and jq. No session: every request carries the protocol version and the
# client's details in _meta, and the Mcp-Method, MCP-Protocol-Version (and Mcp-Name) headers.
#   bash modern.sh server/discover
#   bash modern.sh tools/list
#   bash modern.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}' search_incidents
#   bash modern.sh resources/read '{"uri":"opsdesk://runbooks/checkout"}' opsdesk://runbooks/checkout
# The third argument is the Mcp-Name header: the tool, prompt or resource URI the request is about.
# MCP_CAPABILITIES sets the client capabilities this request declares, for example '{"elicitation":{"form":{}}}'.
M=$1; P=${2:-'{}'}; N=${3:-}
URL=${MCP_URL:-http://localhost:8080/mcp}
CAPS=${MCP_CAPABILITIES:-'{}'}
META=$(jq -cn --argjson caps "$CAPS" '{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"modern.sh","version":"1"},"io.modelcontextprotocol/clientCapabilities":$caps}')
BODY=$(jq -cn --arg m "$M" --argjson p "$P" --argjson meta "$META" '{jsonrpc:"2.0",id:1,method:$m,params:($p + {_meta:(($p._meta // {}) + $meta)})}')
H=(-H "Authorization: Bearer ${OPSDESK_API_KEY:-}" -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" -H "MCP-Protocol-Version: 2026-07-28" -H "Mcp-Method: $M")
[ -n "$N" ] && H+=(-H "Mcp-Name: $N")
# The answer is plain JSON, or an event stream with one message on each line that starts with "data: ". curl adds the HTTP
# status at the end; it is shown when it is not 200.
curl -sSN -w '\nHTTP %{http_code}\n' "$URL" "${H[@]}" -d "$BODY" | while IFS= read -r LINE; do
  case $LINE in
    'data: '*) jq -c . <<< "${LINE#data: }" ;;
    '{'*) jq -c 'if .jsonRpcError then {jsonRpcError} else . end' <<< "$LINE" ;;
    'HTTP 200' | 'HTTP 000') ;;
    'HTTP '*) echo "$LINE" ;;
  esac
done
