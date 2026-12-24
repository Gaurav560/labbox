#!/usr/bin/env bash
# stdio.sh: one 2026-07-28 request over standard input and output, the way a host talks to a server that it starts itself.
# It starts Opsdesk's jar with the command from the Dockerfile, writes the request to its standard input, prints what comes
# out of its standard output, and hangs up. Build the jar first: mvn -q -o package -DskipTests
#   bash stdio.sh server/discover
#   bash stdio.sh tools/list
#   bash stdio.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}'
M=$1; P=${2:-'{}'}
JAR=$(find target -maxdepth 1 -name 'opsdesk-*.jar' -printf '%T@ %p\n' | sort -n | tail -n 1 | cut -d' ' -f2)
[ -n "$JAR" ] || { echo "There is no jar in target yet. Build it: mvn -q -o package -DskipTests"; exit 1; }
META='{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"stdio.sh","version":"1"},"io.modelcontextprotocol/clientCapabilities":{}}'
BODY=$(jq -cn --arg m "$M" --argjson p "$P" --argjson meta "$META" '{jsonrpc:"2.0",id:1,method:$m,params:($p + {_meta:$meta})}') || exit 1
coproc HOST { exec java -jar "$JAR" --spring.profiles.active=stdio; }
PID=$HOST_PID; IN=${HOST[1]}
printf '%s\n' "$BODY" >&"$IN"
ANSWERED=
while read -r LINE; do
  printf '%s\n' "$LINE" | jq -c .
  if [ "$(printf '%s\n' "$LINE" | jq -r .id)" = 1 ]; then ANSWERED=yes; break; fi   # messages without an id are notifications
done <&"${HOST[0]}"
exec {IN}>&-   # hang up: a stdio server ends when its standard input ends
wait "$PID"; CODE=$?
if [ -z "$ANSWERED" ]; then
  echo "Opsdesk ended with exit code $CODE and answered nothing. From its log, /tmp/opsdesk-stdio.log:" >&2
  grep 'Caused by:' /tmp/opsdesk-stdio.log | tail -n 1 >&2
fi
exit "$CODE"
