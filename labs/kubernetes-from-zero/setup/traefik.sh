#!/bin/sh
# Install the Gateway API's CRDs and Traefik (as a Gateway API controller) from k3s's own charts, offline, with Helm.
# Chapter 15's setup runs it. Safe to run again: Helm upgrades what is there.
set -e
[ "$(id -u)" != 0 ] || export HOME=/root      # HOME is the learner's, also for root: leave no files of root's in there
C=/opt/labbox/charts
helm upgrade --install gateway-api-crd "$(ls $C/gateway-api-crd-*.tgz)" -n kube-system --wait >/dev/null
helm upgrade --install traefik-crd "$(ls $C/traefik-crd-*.tgz)" -n kube-system --wait >/dev/null
# Traefik's chart checks for its CRDs through Helm's view of the API: wait until the API server serves them.
kubectl wait --for=condition=Established crd --all --timeout=120s >/dev/null
sleep 3
helm upgrade --install traefik "$(ls $C/traefik-[0-9]*.tgz)" -n kube-system --wait --timeout 5m \
  --set image.repository=rancher/mirrored-library-traefik --set image.tag=3.7.19 \
  --set providers.kubernetesGateway.enabled=true --set gateway.enabled=false \
  --set resources.requests.cpu=20m --set resources.requests.memory=48Mi --set resources.limits.memory=128Mi >/dev/null
kubectl rollout status deployment/traefik -n kube-system --timeout=180s >/dev/null
echo "Installed the Gateway API and Traefik (GatewayClass traefik)."
