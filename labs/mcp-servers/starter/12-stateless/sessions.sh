#!/usr/bin/env bash
# sessions.sh: what a load balancer does to a session. It opens a session on the first copy of Opsdesk (port 8080), then
# asks both copies (8080 and 8081) for their tools with that session id. One line for each request: port, method, HTTP
# status, answer.
JSON=(-H "Content-Type: application/json" -H "Accept: application/json, text/event-stream")
INIT='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"sessions.sh","version":"1"}}}'
HEAD=$(curl -sS -D - -o /dev/null localhost:8080/mcp "${JSON[@]}" -d "$INIT" | tr -d '\r')
[ -n "$HEAD" ] || exit 1
SESSION=$(sed -n 's/^[Mm]cp-[Ss]ession-[Ii]d: //p' <<< "$HEAD")
echo "8080  initialize  $(sed -n '1s/^HTTP[^ ]* \([0-9]*\).*/\1/p' <<< "$HEAD")  ${SESSION:-no session}"
[ -n "$SESSION" ] || exit 1
for PORT in 8080 8081; do
  OUT=$(curl -sS -w '\n%{http_code}' "localhost:$PORT/mcp" "${JSON[@]}" -H "Mcp-Session-Id: $SESSION" \
    -H "MCP-Protocol-Version: 2025-11-25" -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}') || continue
  echo "$PORT  tools/list  ${OUT##*$'\n'}  $(sed -n 's/^data: //p; t; /^{/p' <<< "$OUT" \
    | jq -r 'if .result then "\(.result.tools | length) tools" else .jsonRpcError.message // .error.message end')"
done
