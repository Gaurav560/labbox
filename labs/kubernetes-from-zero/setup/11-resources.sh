#!/bin/sh
# Chapter 11 setup: free chapter 10's memory, and plant the hog (a 100 MB program in a 64 MiB pod) in the namespace
# ch11. Safe to run again by hand (sh /lab/setup/11-resources.sh): it plants a fresh hog. It uses its own copy of
# hog.yaml, so a change in yours does no harm.
set -e
[ "$(id -u)" != 0 ] || export HOME=/root      # HOME is the learner's, also for root: leave no files of root's in there
bash /lab/setup/busboard.sh 11 --if-missing
kubectl delete namespace ch10-staging --ignore-not-found --wait=false >/dev/null
# A namespace being deleted (from an earlier run) refuses new pods: wait until it is gone.
if [ "$(kubectl get namespace ch11 -o jsonpath='{.status.phase}' 2>/dev/null)" = Terminating ]; then
  kubectl wait --for=delete namespace/ch11 --timeout=180s >/dev/null
fi
kubectl create namespace ch11 --dry-run=client -o yaml | kubectl apply -f - >/dev/null
kubectl delete pod hog spin -n ch11 --ignore-not-found --wait=true >/dev/null
kubectl apply -f /lab/setup/11-hog.yaml >/dev/null
# Check confirms the pod was resized, not replaced: remember which pod this is.
uid=$(kubectl get pod hog -n ch11 -o jsonpath='{.metadata.uid}')
kubectl create configmap hog-origin -n ch11 --from-literal=uid="$uid" --dry-run=client -o yaml | kubectl apply -f - >/dev/null
echo "Planted the hog in the namespace ch11."
