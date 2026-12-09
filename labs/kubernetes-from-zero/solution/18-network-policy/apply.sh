#!/usr/bin/env bash
# Chapter 18's solution: deny everything in busboard, then allow DNS and exactly the connections the board uses.
set -euo pipefail
kubectl apply -f k8s/
kubectl rollout status deployment/api -n busboard --timeout=120s
sleep 10
