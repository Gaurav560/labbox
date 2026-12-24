#!/usr/bin/env bash
# eval.sh: asks the real model the questions of evals/golden.yaml and scores the tools it picks. No tool runs.
#   bash eval.sh              every question once; the report is also in target/eval-report.txt
#   bash eval.sh coupon       only the questions with this word in them
#   bash eval.sh coupon 5     the same, five times each
cd "$(dirname "$0")" || exit 1
ARGS="--opsdesk.eval.run=true --server.port=0 --logging.level.root=warn --opsdesk.eval.times=${2:-1}"  # port 0: any free one
[ -n "${1:-}" ] && ARGS="$ARGS --opsdesk.eval.only=$1"
mvn -q -o spring-boot:run -Dspring-boot.run.arguments="$ARGS"
