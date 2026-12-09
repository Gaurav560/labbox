#!/usr/bin/env bash
# Chapter 16's solution: the deployer and dispatcher identities, no API tokens in Busboard's pods, the dispatcher's
# kubeconfig.
set -euo pipefail
kubectl apply -f k8s/
kubectl rollout restart deployment -n busboard
kubectl rollout restart statefulset/db -n busboard
for d in $(kubectl get deploy -n busboard -o name); do kubectl rollout status "$d" -n busboard --timeout=180s; done
kubectl rollout status statefulset/db -n busboard --timeout=180s
bash make-kubeconfig.sh
