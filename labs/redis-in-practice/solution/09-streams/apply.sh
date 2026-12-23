#!/usr/bin/env bash
# For the tests only: chapter 12's tasks, done the way the chapter teaches.
set -euo pipefail
redis-cli DEL orders:stream
first=$(redis-cli XADD orders:stream '*' order o1 item rice)
redis-cli XADD orders:stream '*' order o2 item dal
redis-cli XADD orders:stream '*' order o3 item mangoes
redis-cli XGROUP CREATE orders:stream packing 0
redis-cli XREADGROUP GROUP packing packer1 COUNT 3 STREAMS orders:stream '>'
redis-cli XACK orders:stream packing "$first"
redis-cli XAUTOCLAIM payments:stream billing worker-2 60000 0
for id in $(redis-cli XRANGE payments:stream - + | grep -E '^[0-9]+-[0-9]+$'); do
  redis-cli XACK payments:stream billing "$id"
done
