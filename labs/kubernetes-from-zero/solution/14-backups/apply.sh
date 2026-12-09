#!/usr/bin/env bash
# Chapter 14's solution: the backups claim and the nightly CronJob, one backup run now, then the restore drill.
set -euo pipefail
kubectl apply -f k8s/backups-pvc.yaml -f k8s/db-backup.yaml
kubectl create job backup-now -n busboard --from=cronjob/db-backup
kubectl wait --for=condition=Complete job/backup-now -n busboard --timeout=180s
kubectl delete job restore -n busboard --ignore-not-found --wait=true
kubectl apply -f k8s/restore.yaml
kubectl wait --for=condition=Complete job/restore -n busboard --timeout=180s
