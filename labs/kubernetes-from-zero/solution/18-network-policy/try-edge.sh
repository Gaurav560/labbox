#!/usr/bin/env bash
# Try one connection as if from a Busboard component (chapter 18):
#   bash try-edge.sh web api 80        may a pod labelled component=web open a connection to the Service api, port 80?
#   bash try-edge.sh none db 5432      the same for Postgres, from a pod with no component label
#   bash try-edge.sh outside db 5432   the same from a pod in another namespace (default), where no policy holds
set -euo pipefail
from=$1; host=$2; port=$3
name="edge-$from-$host-$RANDOM"; ns=busboard; address=$host
labels='"app.kubernetes.io/part-of":"busboard"'
case "$from" in
  none) ;;
  outside) ns=default; address=$host.busboard; labels='"app":"outsider"' ;;
  *) labels="$labels,\"app.kubernetes.io/component\":\"$from\"" ;;
esac
# The pod is never ready, so the Service of that component does not send it real requests.
# It waits before it knocks: the policies count for a new pod only after a second or so. A second try, to be sure.
knock="sleep 3; for i in 1 2; do if nc -z -w 2 $address $port 2>/dev/null; then echo open; exit 0; fi; sleep 1; done; echo blocked"
kubectl run "$name" -n "$ns" --image=busybox:1.37 --restart=Never --overrides "{
  \"metadata\": {\"labels\": {$labels}},
  \"spec\": {\"automountServiceAccountToken\": false,
    \"securityContext\": {\"runAsNonRoot\": true, \"runAsUser\": 65534, \"seccompProfile\": {\"type\": \"RuntimeDefault\"}},
    \"containers\": [{\"name\": \"edge\", \"image\": \"busybox:1.37\", \"command\": [\"sh\", \"-c\", \"$knock\"],
      \"readinessProbe\": {\"exec\": {\"command\": [\"false\"]}},
      \"securityContext\": {\"allowPrivilegeEscalation\": false, \"capabilities\": {\"drop\": [\"ALL\"]}},
      \"resources\": {\"requests\": {\"cpu\": \"10m\", \"memory\": \"16Mi\"}, \"limits\": {\"memory\": \"32Mi\"}}}]}}" >/dev/null
kubectl wait --for=jsonpath='{.status.phase}'=Succeeded pod/"$name" -n "$ns" --timeout=60s >/dev/null
printf '%-7s -> %-5s %-5s %s\n' "$from" "$host" "$port" "$(kubectl logs "$name" -n "$ns")"
kubectl delete pod "$name" -n "$ns" --wait=false >/dev/null
