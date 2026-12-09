#!/bin/sh
# Chapter 10 setup: plant Busboard's broken staging copy in the namespace ch10-staging. Safe to run again by hand
# (sh /lab/setup/10-debugging.sh): it puts every fault back.
set -e
cd /workspace/10-debugging
kubectl delete namespace ch10-staging --ignore-not-found --wait=true >/dev/null
kubectl apply -f staging.yaml >/dev/null
# The feed's token, stored under the wrong key (the feed reads a file named feed_token).
kubectl create secret generic feed-token -n ch10-staging --from-file=token=/workspace/busboard/secrets/feed_token.txt >/dev/null
echo "Planted Busboard's broken staging copy in the namespace ch10-staging."
