#!/usr/bin/env bash
# Chapter 3's solution: the API as a Deployment (two copies, with the reason recorded), the bare pod removed.
set -euo pipefail
kubectl delete pod api-solo -n busboard --ignore-not-found
kubectl apply -f k8s/api.yaml
kubectl rollout status deployment/api -n busboard --timeout=120s
