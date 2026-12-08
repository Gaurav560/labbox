#!/usr/bin/env bash
# A hard disk limit per learner (owner, 9 December): learners' files live on their own XFS disk (labboxvols, mounted
# with prjquota at the volumes folder), and every learner folder u<id> becomes XFS project <id> with a hard limit.
# The app's own soft limit (DISK_QUOTA_MB, 500 MB of a learner's files) still answers first with a friendly message;
# this limit is the floor under it, covering the lab databases too, so one learner can never fill the server's disk.
# Run by labbox-volume-quota.timer every minute, as root. Safe to run again: folders already done are skipped.
set -euo pipefail
MNT="${MNT:-/srv/labbox/prod/volumes}"
LIMIT="${LIMIT:-2g}"
DONE=/var/lib/labbox-quota
mountpoint -q "$MNT" || { echo "$MNT is not a mount point: nothing to do" >&2; exit 0; }
mkdir -p "$DONE"
for d in "$MNT"/u*/; do
  [ -d "$d" ] || continue
  id="$(basename "$d")"; id="${id#u}"
  [[ "$id" =~ ^[0-9]+$ ]] || continue
  [ -e "$DONE/$id" ] && continue
  xfs_quota -x -c "project -s -p ${d%/} $id" "$MNT" >/dev/null   # tag the folder and everything in it; new files inherit
  xfs_quota -x -c "limit -p bhard=$LIMIT $id" "$MNT"
  touch "$DONE/$id"
  echo "u$id: hard limit $LIMIT"
done
