#!/usr/bin/env bash
# Chapter 8's solution: nginx's config as the ConfigMap web-config, the web front with its two Services.
set -euo pipefail
kubectl create configmap web-config -n busboard --from-file=default.conf --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/web.yaml
kubectl rollout restart deployment/web -n busboard
kubectl rollout status deployment/web -n busboard --timeout=120s
