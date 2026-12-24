#!/bin/sh
# Chapter 10 setup: plant Busboard's broken staging copy in the namespace ch10-staging. Safe to run again by hand
# (sh /lab/setup/10-debugging.sh): it puts every fault back into the cluster. Your own files are not touched: to repair
# from the beginning, take the broken manifest again as well:
#   cp /lab/setup/10-staging.yaml /workspace/10-debugging/staging.yaml
set -e
[ "$(id -u)" != 0 ] || export HOME=/root      # HOME is the learner's, also for root: leave no files of root's in there
bash /lab/setup/busboard.sh 10 --if-missing
kubectl delete namespace ch10-staging --ignore-not-found --wait=true >/dev/null
kubectl apply -f /lab/setup/10-staging.yaml >/dev/null
# The feed's token, stored under the wrong key (the feed reads a file named feed_token).
kubectl create secret generic feed-token -n ch10-staging --from-file=token=/workspace/busboard/secrets/feed_token.txt >/dev/null
echo "Planted Busboard's broken staging copy in the namespace ch10-staging."
