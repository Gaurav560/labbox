#!/usr/bin/env bash
# Chapter 4's solution: the api Service, Redis with its Service fixed, and the NodePort for this machine.
set -euo pipefail
kubectl apply -f k8s/
kubectl rollout status deployment/cache -n busboard --timeout=120s
