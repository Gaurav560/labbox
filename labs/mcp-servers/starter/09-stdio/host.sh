#!/usr/bin/env bash
# host.sh: does what an MCP host (Claude Desktop, Claude Code, an IDE) does with mcp.json. For each server it runs the
# command from another folder (/tmp), over stdio, says hello, lists the tools, and calls one if you name it:
#   bash host.sh                                   start, initialize, list tools
#   bash host.sh runbook_file '{"name":"payments-api-settlement.md"}'
# Like a real host, it stops at the first line on stdout that is not a JSON-RPC message. And like the official TypeScript and
# Python libraries, it passes only six variables of its own environment on to the server (HOME, LOGNAME, PATH, SHELL, TERM,
# USER). Whatever else the server needs stands in "env" in mcp.json.
# Exit code: 0 when every server answered, 1 when one did not.
set -u
trap '' PIPE  # a server that is already gone must not end this script too
STATUS=0
CONFIG="$(cd "$(dirname "$0")" && pwd)/mcp.json"
TOOL=${1:-}
ARGS=${2:-'{}'}
cd /tmp
PASSED_ON=()
for v in HOME LOGNAME PATH SHELL TERM USER; do [ -n "${!v+x}" ] && PASSED_ON+=("$v=${!v}"); done

for name in $(jq -r '.mcpServers | keys[]' "$CONFIG"); do
  cmd=$(jq -r --arg n "$name" '.mcpServers[$n].command' "$CONFIG")
  mapfile -t args < <(jq -r --arg n "$name" '.mcpServers[$n].args[]?' "$CONFIG")
  mapfile -t vars < <(jq -r --arg n "$name" '.mcpServers[$n].env // {} | to_entries[] | "\(.key)=\(.value)"' "$CONFIG")
  echo "host: starting $name: $(printf '%q ' "$cmd" "${args[@]}") (in $(pwd))"
  coproc SERVER { exec env -i "${PASSED_ON[@]}" "${vars[@]}" "$cmd" "${args[@]}" 2>"/tmp/host-$name.stderr"; }
  PID=$SERVER_PID
  exec {FROM}<&"${SERVER[0]}" {TO}>&"${SERVER[1]}"  # the server's stdout and stdin

  # reply ID: reads stdout until the response with this id; prints it. Fails on a line that is not JSON.
  reply() {
    local line
    while IFS= read -r -t 60 line <&"$FROM"; do
      if ! jq -e . >/dev/null 2>&1 <<<"$line"; then
        echo "host: stdout is not JSON-RPC, giving up on $name. The line was:"; echo "  $line"; return 1
      fi
      if [ "$(jq -r '.id // empty' <<<"$line")" = "$1" ]; then echo "$line"; return 0; fi
    done
    echo "host: no answer from $name. The last lines of its stderr (all of it is in /tmp/host-$name.stderr):"
    tail -3 "/tmp/host-$name.stderr" | sed 's/^/  /'; return 1
  }
  send() { printf '%s\n' "$1" >&"$TO"; } 2>/dev/null

  send '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"host.sh","version":"1"}}}'
  if init=$(reply 1); then
    echo "host: $name is $(jq -r '.result.serverInfo.name + " " + .result.serverInfo.version' <<<"$init")"
    send '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    send '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
    if tools=$(reply 2); then
      echo "host: tools: $(jq -r '[.result.tools[].name] | join(", ")' <<<"$tools")"
    else
      echo "$tools"; STATUS=1
    fi
    if [ -n "$TOOL" ]; then
      send "{\"jsonrpc\":\"2.0\",\"id\":3,\"method\":\"tools/call\",\"params\":{\"name\":\"$TOOL\",\"arguments\":$ARGS}}"
      if out=$(reply 3); then
        jq -r '.error.message // empty, (.result.content[]? | select(.type == "text") | .text)' <<<"$out"
      else
        echo "$out"; STATUS=1
      fi
    fi
  else
    echo "$init"; STATUS=1
  fi
  exec {FROM}<&- {TO}>&-
  kill "$PID" 2>/dev/null
  wait "$PID" 2>/dev/null
done
exit $STATUS
