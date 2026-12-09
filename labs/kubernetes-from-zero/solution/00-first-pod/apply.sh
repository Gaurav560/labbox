#!/usr/bin/env bash
# Chapter 0's solution, done as a learner would: build the images, start the pod, kill its app container once.
set -euo pipefail
bash ../busboard/build.sh
kubectl apply -f api-pod.yaml
kubectl wait --for=condition=Ready pod/api-solo --timeout=120s
sleep 5
docker kill "$(docker ps -q --filter name=k8s_api_api-solo_default)"
for _ in $(seq 60); do
  [ "$(kubectl get pod api-solo -o jsonpath='{.status.containerStatuses[0].restartCount}')" -ge 1 ] && break
  sleep 1
done
kubectl wait --for=condition=Ready pod/api-solo --timeout=60s
