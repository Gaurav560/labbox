#!/usr/bin/env bash
# Chapter 15's solution: Busboard's Gateway and route, then the canary with a 90/10 split of /api.
set -euo pipefail
kubectl apply -f k8s/gateway.yaml -f k8s/api-canary.yaml
kubectl wait --for=condition=Programmed gateway/busboard -n busboard --timeout=120s
kubectl rollout status deployment/api-canary -n busboard --timeout=120s
kubectl apply -f k8s/route.yaml
kubectl wait --for=condition=Accepted=True httproute/board -n busboard --timeout=60s 2>/dev/null || sleep 5
