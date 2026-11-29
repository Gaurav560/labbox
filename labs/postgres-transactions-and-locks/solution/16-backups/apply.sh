#!/usr/bin/env bash
# Used only by `labbox test-lab`: what the learner runs in chapter 16.
set -euo pipefail
pg_dump --format=custom --file=gridpay.dump gridpay
createdb gridpay_restore
pg_restore --jobs=2 --dbname=gridpay_restore gridpay.dump
createdb gridpay_nightly
pg_restore --dbname=gridpay_nightly /tmp/gridpay-backups/nightly.dump
bash nightly_backup.sh
