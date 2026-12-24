#!/usr/bin/env bash
# Chapter 12's solution: build API 1.2.0, roll it out with no request lost, then try a bad hotfix (a Redis address
# that does not exist), let the rollout stall at its deadline, and roll it back.
set -euo pipefail
docker build -q -t busboard-api:1.2.0 --build-arg VERSION=1.2.0 api-1.2.0
kubectl apply -f k8s/web.yaml -f k8s/api.yaml
kubectl rollout status deployment/web -n busboard --timeout=120s
kubectl rollout status deployment/api -n busboard --timeout=180s
kubectl set env deployment/api -n busboard REDIS_URL=redis://cache-v2:6379/0
kubectl annotate deployment/api -n busboard --overwrite kubernetes.io/change-cause="hotfix: cache moved to cache-v2"
kubectl rollout status deployment/api -n busboard --timeout=90s || true   # stalls: ProgressDeadlineExceeded
kubectl rollout undo deployment/api -n busboard
kubectl rollout status deployment/api -n busboard --timeout=180s
