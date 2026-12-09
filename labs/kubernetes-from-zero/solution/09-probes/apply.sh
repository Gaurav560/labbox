#!/usr/bin/env bash
# Chapter 9's solution: the API with startup, readiness and liveness probes (liveness never asks about the database).
set -euo pipefail
kubectl apply -f k8s/api.yaml
kubectl rollout status deployment/api -n busboard --timeout=180s
