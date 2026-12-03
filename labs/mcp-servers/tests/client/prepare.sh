# Runs in the copy of the learner's project before the checks: builds the Opsdesk jar the assistant starts over stdio.
(cd opsdesk && MAVEN_OPTS="-Xmx256m" mvn -o -q -B package -Dmaven.test.skip=true > /tmp/check/client-opsdesk-package.log 2>&1) || true
