#!/usr/bin/env bash
# Chapter 24's solution: fix the drift release_check.py finds, release chart 1.0.0, pass the checklist and the drill.
set -euo pipefail
kubectl label namespace busboard pod-security.kubernetes.io/enforce=restricted --overwrite
kubectl apply -f ../19-disruptions/k8s/pdb.yaml
kubectl patch cronjob db-backup -n busboard -p '{"spec":{"suspend":false}}'
helm upgrade busboard charts/busboard -n busboard --wait --timeout 5m
python3 release_check.py
