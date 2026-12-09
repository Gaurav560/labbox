#!/bin/sh
# Chapter 5 setup: a month of recorded GPS pings (120 MB), the kind of file that sits next to code and should never
# reach a build. Safe to run again by hand: bash /lab/setup/05-first-dockerfile.sh
set -e
mkdir -p /workspace/05-first-dockerfile/recordings
cd /workspace/05-first-dockerfile/recordings
[ -f gps-2026-11.ndjson ] || yes '{"bus":"VCB-0412","route":"7","lat":21.17024,"lon":72.83106,"speed_kmh":23,"t":"2026-11-30T08:15:02+05:30"}' \
  | head -c 125829120 > gps-2026-11.ndjson
echo "recordings/gps-2026-11.ndjson: $(du -h gps-2026-11.ndjson | cut -f1)"
