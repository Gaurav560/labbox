#!/usr/bin/env bash
# Try one connection as if from a Busboard component (chapter 18):
#   bash try-edge.sh web api 8080      may a pod labelled component=web open a connection to api:8080?
#   bash try-edge.sh none db 5432      the same from a pod with no component label
set -euo pipefail
from=$1; host=$2; port=$3
name="edge-$from-$host-$RANDOM"
labels='"app.kubernetes.io/part-of":"busboard"'
[ "$from" != none ] && labels="$labels,\"app.kubernetes.io/component\":\"$from\""
kubectl run "$name" -n busboard --image=busybox:1.37 --restart=Never --overrides "{
  \"metadata\": {\"labels\": {$labels}},
  \"spec\": {\"automountServiceAccountToken\": false,
    \"securityContext\": {\"runAsNonRoot\": true, \"runAsUser\": 65534, \"seccompProfile\": {\"type\": \"RuntimeDefault\"}},
    \"containers\": [{\"name\": \"edge\", \"image\": \"busybox:1.37\",
      \"command\": [\"sh\", \"-c\", \"if nc -z -w 2 $host $port; then echo open; else echo blocked; fi\"],
      \"securityContext\": {\"allowPrivilegeEscalation\": false, \"capabilities\": {\"drop\": [\"ALL\"]}},
      \"resources\": {\"requests\": {\"cpu\": \"10m\", \"memory\": \"16Mi\"}, \"limits\": {\"memory\": \"32Mi\"}}}]}}" >/dev/null
kubectl wait --for=jsonpath='{.status.phase}'=Succeeded pod/"$name" -n busboard --timeout=60s >/dev/null
printf '%-6s -> %-6s %-5s %s\n' "$from" "$host" "$port" "$(kubectl logs "$name" -n busboard)"
kubectl delete pod "$name" -n busboard --wait=false >/dev/null
