#!/usr/bin/env bash
# probe.sh: asks the real model to do two things with the notes on INC-2043, three times each, and shows what it did.
#   bash probe.sh       the report is also in target/probe-report.txt
#   bash probe.sh 5     five times each
cd "$(dirname "$0")" || exit 1
mvn -q -o spring-boot:run -Dspring-boot.run.arguments="--opsdesk.probe.run=true --server.port=0 --logging.level.root=warn --opsdesk.probe.times=${1:-3}"
