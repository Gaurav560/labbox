#!/bin/sh
# Chapter 18 setup (as root): build busboard-feed:leaky, an image whose Dockerfile deleted a token in a later layer.
# The token is new for every machine; the build folder is removed afterwards, so the image is the only copy.
set -e
export HOME=/root  # never leave root-owned files in the learner's ~/.docker
if docker image inspect busboard-feed:leaky >/dev/null 2>&1 && [ -f /root/.leaky-token ]; then
  echo "busboard-feed:leaky is already here."; exit 0
fi
tmp=$(mktemp -d)
cp /lab/setup/18-leaky/Dockerfile "$tmp/"
printf 'vcb-feed-%s\n' "$(head -c 8 /dev/urandom | od -An -tx1 | tr -d ' \n')" > "$tmp/feed_token.txt"
docker pull -q busybox:1.37 >/dev/null
docker build -q -t busboard-feed:leaky "$tmp" >/dev/null
cp "$tmp/feed_token.txt" /root/.leaky-token && chmod 600 /root/.leaky-token
rm -rf "$tmp"
echo "Built busboard-feed:leaky."
