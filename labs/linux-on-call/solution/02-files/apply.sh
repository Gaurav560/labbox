#!/usr/bin/env bash
# Does, in the learner's 02-files folder, the two tasks that are done with commands.
set -euo pipefail
( cd downloads; mkdir -p invoices photos; mv ./*.pdf invoices/; mv ./*.jpg photos/; rm ./*.tmp )
rm -rf targets-backup
cp -r targets targets-backup
