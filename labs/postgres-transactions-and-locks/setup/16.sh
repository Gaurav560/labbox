#!/usr/bin/env bash
# Chapter 16: last night's backup, made by the nightly script as it is (it skips the rows of recharges).
set -euo pipefail
mkdir -p /tmp/gridpay-backups
rm -f /tmp/gridpay-backups/nightly.dump
pg_dump --format=custom --exclude-table-data=recharges --file=/tmp/gridpay-backups/nightly.dump gridpay
chmod 755 /tmp/gridpay-backups
chmod 644 /tmp/gridpay-backups/nightly.dump
