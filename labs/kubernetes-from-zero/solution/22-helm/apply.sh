#!/usr/bin/env bash
# Chapter 22's solution: Busboard as a Helm release, taken over from Kustomize, upgraded once, rolled back, tested.
set -euo pipefail
helm lint charts/busboard
helm upgrade --install busboard charts/busboard -n busboard --take-ownership --force-conflicts --wait --timeout 5m
helm upgrade busboard charts/busboard -n busboard --set board.refreshSeconds=10 --wait --timeout 5m
helm rollback busboard 1 -n busboard --wait --timeout 5m
helm test busboard -n busboard
