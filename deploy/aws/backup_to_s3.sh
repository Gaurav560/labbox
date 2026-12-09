#!/usr/bin/env bash
# Copies the nightly database backups to S3 (owner, 9 December: "backup okay"). The worker writes
# labbox-YYYYMMDD-HHMMSS.dump to BACKUP_DIR at 21:00 UTC; labbox-backup-s3.timer runs this at 21:30 UTC.
# The server's role (labbox-backup) may only add files to this bucket; the bucket deletes them after 30 days.
# sync uploads only what is not there yet and never deletes in S3.
set -euo pipefail
BUCKET="${BACKUP_BUCKET:-labbox-backups-e7ec0133}"
DIR="${BACKUP_DIR:-/srv/labbox/prod/backups}"
export AWS_REGION=ap-south-1
aws s3 sync "$DIR" "s3://$BUCKET/db/" --exclude "*" --include "*.dump" --only-show-errors --no-progress
echo "backups in $DIR copied to s3://$BUCKET/db/"
