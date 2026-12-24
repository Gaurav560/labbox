#!/bin/sh
# Chapter 12 setup: remove chapter 11's hog and its namespace, to give their memory back.
set -e
[ "$(id -u)" != 0 ] || export HOME=/root      # HOME is the learner's, also for root: leave no files of root's in there
bash /lab/setup/busboard.sh 12 --if-missing
kubectl delete namespace ch11 --ignore-not-found --wait=false >/dev/null
echo "Removed the namespace ch11."
