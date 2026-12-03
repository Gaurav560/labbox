# Runs in the copy of the learner's project before the checks: builds the jar that mcp.json starts.
MAVEN_OPTS="-Xmx256m" mvn -o -q -B package -Dmaven.test.skip=true > /tmp/check/stdio-package.log 2>&1 || true
