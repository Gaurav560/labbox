#!/usr/bin/env bash
# Chapter 7's solution: the database's credentials, Postgres as a StatefulSet, the migrations as a ConfigMap and a Job.
set -euo pipefail
kubectl create secret generic db-credentials -n busboard --from-literal=password=busboard \
  --from-literal=pgpass='*:*:*:postgres:busboard' --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/db.yaml
kubectl rollout status statefulset/db -n busboard --timeout=180s
kubectl create configmap migrations -n busboard --from-file=../busboard/migrations --dry-run=client -o yaml | kubectl apply -f -
kubectl delete job migrate -n busboard --ignore-not-found
kubectl apply -f k8s/migrate.yaml
kubectl wait --for=condition=Complete job/migrate -n busboard --timeout=180s
