#!/usr/bin/env bash
# ready.sh: may this release go out? It checks what a program can check. It needs no network, no token and no model, and it
# ends with exit code 1 if something is wrong. So a pipeline can run it after every change, and stop there.
#   mvn -q -o package -DskipTests && bash ready.sh
cd "$(dirname "$0")" || exit 1
CODE=0
ok()   { echo "ok    $1"; }
stop() { echo "STOP  $1"; CODE=1; }

# One release, one number, in four places.
POM=$(grep -A 1 '<artifactId>opsdesk</artifactId>' pom.xml | sed -n 's/.*<version>\(.*\)<\/version>.*/\1/p')
SERVER=$(sed -n 's/^spring\.ai\.mcp\.server\.version=//p' src/main/resources/application.properties)
ENTRY=$(jq -r .version server.json)
IMAGE=$(jq -r '(.packages[0].identifier // "") | sub("^.*:"; "")' server.json)
if [ "$POM $POM $POM" = "$SERVER $ENTRY $IMAGE" ]; then ok "one version everywhere: $POM"
else stop "one release needs one version. The pom says $POM, the server $SERVER, the entry $ENTRY, the image $IMAGE."; fi

# The jar starts with the image's command, and lists its tools with their arguments.
TOOLS=$(bash stdio.sh tools/list | jq -r '.result.tools[] | "\(.name)(\(.inputSchema.properties // {} | keys | join(", ")))"' | sort)
if [ -z "$TOOLS" ]; then stop "the jar did not start and answer. Try: bash stdio.sh tools/list"; exit "$CODE"; fi
ok "the jar starts as it does in the image, and answers over standard input and output"

# Whoever calls a tool of the last release must still find it, with the same arguments.
GONE=$(comm -23 <(sort released-tools.txt) <(echo "$TOOLS") | paste -sd ';' | sed 's/;/, /g')
NEW=$(comm -13 <(sort released-tools.txt) <(echo "$TOOLS") | paste -sd ';' | sed 's/;/, /g')
if [ -z "$GONE" ]; then ok "all $(wc -l < released-tools.txt) tools of the last release are still there. New: ${NEW:-nothing}"
else stop "gone since the last release: $GONE. Whoever calls it gets an error. Keep it for now, or call this release $((${POM%%.*} + 1)).0.0."; fi
exit "$CODE"
