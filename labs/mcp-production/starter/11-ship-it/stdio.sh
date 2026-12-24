#!/usr/bin/env bash
# stdio.sh: one 2026-07-28 request over standard input and output, the way a host talks to a server that it starts itself.
# It starts Opsdesk's jar with the command from the Dockerfile, writes the request to its standard input, prints what comes
# out of its standard output, and hangs up. Build the jar first: mvn -q -o package -DskipTests
#   bash stdio.sh server/discover
#   bash stdio.sh tools/list
#   bash stdio.sh tools/call '{"name":"search_incidents","arguments":{"service":"CHECKOUT"}}'
# START is the command that starts Opsdesk. Set it to start something else, for example the image, on a computer with Docker:
#   START="docker run -i -e OPSDESK_STATE_SECRET opsdesk:1.1.0" bash stdio.sh server/discover
M=$1; P=${2:-'{}'}
if [ -z "${START:-}" ]; then
  JAR=target/opsdesk-$(grep -A 1 '<artifactId>opsdesk</artifactId>' pom.xml | sed -n 's/.*<version>\(.*\)<\/version>.*/\1/p').jar
  [ -e "$JAR" ] || { echo "There is no $JAR yet. Build it: mvn -q -o package -DskipTests" >&2; exit 1; }
  START="java -jar $JAR --spring.profiles.active=stdio"
fi
META='{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"stdio.sh","version":"1"},"io.modelcontextprotocol/clientCapabilities":{}}'
BODY=$(jq -cn --arg m "$M" --argjson p "$P" --argjson meta "$META" '{jsonrpc:"2.0",id:1,method:$m,params:($p + {_meta:$meta})}') || exit 1
coproc HOST { exec $START; }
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
