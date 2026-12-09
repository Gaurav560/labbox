#!/usr/bin/env bash
# Chapter 6's solution: Redis on a claim of its own (append-only, Recreate), and the Retain storage class.
set -euo pipefail
kubectl apply -f k8s/cache-data.yaml -f k8s/cache.yaml
kubectl apply -f storageclass.yaml
kubectl rollout status deployment/cache -n busboard --timeout=120s
