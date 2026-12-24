# Runs in the copy of the learner's project before the checks. Paths under /workspace/09-stdio (the learner's folder) mean this
# copy here, wherever they are written: in mcp.json (the check translates those) or in the settings files. Then it builds the
# jar that mcp.json starts.
grep -rlF /workspace/09-stdio src/main 2>/dev/null | while IFS= read -r f; do sed -i "s#/workspace/09-stdio#$PWD#g" "$f"; done
MAVEN_OPTS="-Xmx256m" mvn -o -q -B package -Dmaven.test.skip=true > /tmp/check/stdio-package.log 2>&1 || true
