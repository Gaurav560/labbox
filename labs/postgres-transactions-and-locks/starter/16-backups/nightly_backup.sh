#!/usr/bin/env bash
# Chapter 16: Gridpay's nightly backup, as cron runs it at 01:00 from this folder (cron then copies nightly.dump to
# /tmp/gridpay-backups/, where you will find last night's). Run it yourself with:  bash nightly_backup.sh
# Someone added --exclude-table-data last spring "because the backup was getting slow".
# TODO (task restore_check): after you have tested last night's backup, fix this script so that it backs up everything.
set -euo pipefail
pg_dump --format=custom --exclude-table-data=recharges --file=nightly.dump gridpay
