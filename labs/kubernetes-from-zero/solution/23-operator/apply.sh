#!/usr/bin/env bash
# Chapter 23's solution: the BusRoute CRD and Varunpur's six routes, the operator's image, rights and Deployment.
set -euo pipefail
kubectl apply -f k8s/crd.yaml
kubectl wait --for=condition=Established crd/busroutes.busboard.io --timeout=60s
kubectl apply -f k8s/routes.yaml
docker build -q -t busroute-operator:1.0.0 operator
kubectl apply -f k8s/operator.yaml
kubectl rollout status deployment/busroute-operator -n busboard --timeout=180s
for _ in $(seq 60); do
  [ "$(kubectl get busroutes -n busboard -o jsonpath='{.items[*].status.phase}' | tr ' ' '\n' | grep -c Synced)" -ge 6 ] && break
  sleep 2
done
