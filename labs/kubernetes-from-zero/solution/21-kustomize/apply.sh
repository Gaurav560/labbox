#!/usr/bin/env bash
# Chapter 21's solution: Busboard from one base, production applied (with the refresh time changed to 3 seconds,
# which rolls the API out by itself), staging only built.
set -euo pipefail
kubectl kustomize overlays/staging >/dev/null
kubectl apply -k overlays/prod
for d in api cache feed web; do kubectl rollout status deployment/$d -n busboard --timeout=180s; done
kubectl rollout status statefulset/db -n busboard --timeout=180s
sleep 8
