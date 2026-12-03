#!/usr/bin/env bash
# host.sh: does what an MCP host (Claude Desktop, Claude Code, an IDE) does with mcp.json. For each server it runs the
# command from another folder (/tmp), over stdio, says hello, lists the tools, and calls one if you name it:
#   bash host.sh                                   start, initialize, list tools
#   bash host.sh runbook_file '{"name":"payments-api-settlement.md"}'
# Like a real host, it stops at the first line on stdout that is not a JSON-RPC message.
set -u
CONFIG="$(cd "$(dirname "$0")" && pwd)/mcp.json"
TOOL=${1:-}
ARGS=${2:-'{}'}
cd /tmp

for name in $(jq -r '.mcpServers | keys[]' "$CONFIG"); do
  cmd=$(jq -r --arg n "$name" '.mcpServers[$n].command' "$CONFIG")
  mapfile -t args < <(jq -r --arg n "$name" '.mcpServers[$n].args[]?' "$CONFIG")
  echo "host: starting $name: $cmd ${args[*]}  (in $(pwd))"
  coproc SERVER { "$cmd" "${args[@]}" 2>"/tmp/host-$name.stderr"; }

  # reply ID: reads stdout until the response with this id; prints it. Fails on a line that is not JSON.
  reply() {
    local line
    while IFS= read -r -t 60 line <&"${SERVER[0]}"; do
      if ! jq -e . >/dev/null 2>&1 <<<"$line"; then
        echo "host: stdout is not JSON-RPC, giving up on $name. The line was:"; echo "  $line"; return 1
      fi
      if [ "$(jq -r '.id // empty' <<<"$line")" = "$1" ]; then echo "$line"; return 0; fi
    done
    echo "host: no answer from $name (see /tmp/host-$name.stderr)"; return 1
  }
  send() { printf '%s\n' "$1" >&"${SERVER[1]}"; }

  send '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"host.sh","version":"1"}}}'
  if init=$(reply 1); then
    echo "host: $name is $(jq -r '.result.serverInfo.name + " " + .result.serverInfo.version' <<<"$init")"
    send '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    send '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
    tools=$(reply 2) && echo "host: tools: $(jq -r '[.result.tools[].name] | join(", ")' <<<"$tools")"
    if [ -n "$TOOL" ]; then
      send "{\"jsonrpc\":\"2.0\",\"id\":3,\"method\":\"tools/call\",\"params\":{\"name\":\"$TOOL\",\"arguments\":$ARGS}}"
      out=$(reply 3) && jq -r '.result.content[]? | select(.type == "text") | .text' <<<"$out"
    fi
  else
    echo "$init"
  fi
  kill "$SERVER_PID" 2>/dev/null
  wait "$SERVER_PID" 2>/dev/null
done
