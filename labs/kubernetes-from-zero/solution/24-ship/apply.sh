#!/usr/bin/env bash
# Chapter 24's solution: put back what the week changed, release chart 1.0.0, pass the checklist and the drill, and complete the report.
set -euo pipefail
kubectl label namespace busboard pod-security.kubernetes.io/enforce=restricted --overwrite
kubectl apply -f - <<'PDB'
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata: {name: db, namespace: busboard, labels: {app.kubernetes.io/part-of: busboard}}
spec:
  maxUnavailable: 0
  selector: {matchLabels: {app.kubernetes.io/component: db}}
PDB
kubectl patch cronjob db-backup -n busboard -p '{"spec":{"suspend":false}}'
helm upgrade busboard charts/busboard -n busboard --wait --timeout 5m
python3 release_check.py --drill | tee /tmp/drill.txt
dump=$(grep -o '/backups/[^ ]*\.dump' /tmp/drill.txt)
sed -i "s|^backup_file:.*|backup_file: $dump|" drill-report.txt
