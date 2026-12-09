#!/usr/bin/env bash
# Chapter 13's solution: the API's HorizontalPodAutoscaler (2 to 4 copies at 60% CPU), waiting until it reads metrics.
set -euo pipefail
kubectl apply -f k8s/hpa.yaml
for _ in $(seq 90); do
  [ -n "$(kubectl get hpa api -n busboard -o jsonpath='{.status.currentMetrics[0].resource.current.averageUtilization}')" ] && break
  sleep 2
done
