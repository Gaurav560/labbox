#!/usr/bin/env bash
# Chapter 9's solution: the API with startup, readiness and liveness probes (liveness never asks about the database), and one readiness
# probe each for Postgres and nginx.
set -euo pipefail
kubectl apply -f k8s/api.yaml -f k8s/db.yaml -f k8s/web.yaml
kubectl rollout status statefulset/db -n busboard --timeout=180s
kubectl rollout status deployment/web -n busboard --timeout=120s
kubectl rollout status deployment/api -n busboard --timeout=180s
