#!/usr/bin/env bash
# Chapter 20's solution: API 1.3.0 with /metrics, the canary retired, Prometheus in its own namespace with Busboard's
# alert rules.
set -euo pipefail
docker build -q -t busboard-api:1.3.0 --build-arg VERSION=1.3.0 api-1.3.0
kubectl apply -f k8s/route.yaml
kubectl delete deployment,service api-canary -n busboard --ignore-not-found
kubectl apply -f k8s/api-policy.yaml -f k8s/api.yaml
kubectl apply -f k8s/monitoring.yaml
kubectl create configmap prometheus-config -n monitoring --from-file=prometheus/ --dry-run=client -o yaml | kubectl apply -f -
kubectl rollout restart deployment/prometheus -n monitoring
kubectl rollout status deployment/api -n busboard --timeout=180s
kubectl rollout status deployment/prometheus -n monitoring --timeout=180s
sleep 30
