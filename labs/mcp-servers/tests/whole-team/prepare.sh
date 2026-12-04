# Runs in the copy of the learner's project before the checks: builds the Opsdesk jar the check starts on port 8080.
(cd opsdesk && MAVEN_OPTS="-Xmx256m" mvn -o -q -B package -Dmaven.test.skip=true > /tmp/check/whole-team-opsdesk-package.log 2>&1) || true
