#!/usr/bin/env bash
# Chapter 16: Gridpay's nightly backup, as cron runs it at 01:00 from this folder (cron then copies nightly.dump to
# /tmp/gridpay-backups/, where you will find last night's). Run it yourself with:  bash nightly_backup.sh
# Everything, every night: a backup that skips a table is not a backup of Gridpay.
set -euo pipefail
pg_dump --format=custom --file=nightly.dump gridpay
