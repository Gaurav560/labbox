#!/bin/sh
# Chapter 17 setup (as root): a file only root may read, for the lesson on the docker group.
set -e
if [ ! -f /root/depot-key.txt ]; then
  printf 'VCB-DEPOT-%s\n' "$(head -c 6 /dev/urandom | od -An -tx1 | tr -d ' \n')" > /root/depot-key.txt
fi
chmod 600 /root/depot-key.txt
chmod 700 /root
echo "Planted /root/depot-key.txt (root only)."
