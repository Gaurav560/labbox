#!/bin/sh
# Chapter 5 setup: the two files that sit next to code and should never reach a build: a month of recorded GPS pings
# (120 MB) and a .env file with a token. Safe to run again by hand: bash /lab/setup/05-first-dockerfile.sh
set -e
mkdir -p /workspace/05-first-dockerfile/recordings
cd /workspace/05-first-dockerfile
[ -f .env ] || printf '%s\n' "# The live GPS feed's token. Never ship this file inside an image." "FEED_TOKEN=vcb-feed-7Qm2x9Lp4" > .env
cd recordings
[ -f gps-2026-11.ndjson ] || yes '{"bus":"VCB-0412","route":"7","lat":21.17024,"lon":72.83106,"speed_kmh":23,"t":"2026-11-30T08:15:02+05:30"}' \
  | head -c 125829120 > gps-2026-11.ndjson
echo "recordings/gps-2026-11.ndjson: $(du -h gps-2026-11.ndjson | cut -f1)"
