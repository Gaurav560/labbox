#!/usr/bin/env bash
# Chapter 1's solution: Busboard's namespace, the API pod moved into it, the old one in default removed.
set -euo pipefail
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/api-pod.yaml
kubectl delete pod api-solo -n default --ignore-not-found
kubectl wait --for=condition=Ready pod/api-solo -n busboard --timeout=120s
