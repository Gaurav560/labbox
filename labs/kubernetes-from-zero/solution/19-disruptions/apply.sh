#!/usr/bin/env bash
# Chapter 19's solution: disruption budgets, a grace period, preferred anti-affinity for the API, and the database's
# PriorityClass.
set -euo pipefail
kubectl apply -f k8s/priority.yaml -f k8s/pdb.yaml
kubectl apply -f k8s/api.yaml -f k8s/db.yaml
kubectl rollout status deployment/api -n busboard --timeout=180s
kubectl rollout status statefulset/db -n busboard --timeout=180s
