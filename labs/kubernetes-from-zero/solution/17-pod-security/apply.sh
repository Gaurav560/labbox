#!/usr/bin/env bash
# Chapter 17's solution: every workload hardened, the finished Jobs re-run as non-root, the namespace enforcing
# restricted, and Busboard's own guardrails.
set -euo pipefail
kubectl delete job migrate restore -n busboard --ignore-not-found --wait=true
kubectl delete job backup-now -n busboard --ignore-not-found --wait=true
kubectl apply -f k8s/
for d in $(kubectl get deploy -n busboard -o name); do kubectl rollout status "$d" -n busboard --timeout=180s; done
kubectl rollout status statefulset/db -n busboard --timeout=180s
kubectl wait --for=condition=Complete job/migrate job/restore -n busboard --timeout=180s
kubectl apply -f guardrails.yaml
