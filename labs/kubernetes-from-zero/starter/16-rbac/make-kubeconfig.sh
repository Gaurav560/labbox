#!/usr/bin/env bash
# Make dispatcher.kubeconfig (chapter 16): the cluster's address and CA from your own kubeconfig, plus a token for the
# ServiceAccount dispatcher, valid for 24 hours. Run it again to get a fresh one.
set -euo pipefail
cd "$(dirname "$0")"
server=$(kubectl config view --raw -o jsonpath='{.clusters[0].cluster.server}')
kubectl config view --raw -o jsonpath='{.clusters[0].cluster.certificate-authority-data}' | base64 -d > /tmp/cluster-ca.crt
token=$(kubectl create token dispatcher -n busboard --duration=24h)
rm -f dispatcher.kubeconfig
export KUBECONFIG=dispatcher.kubeconfig
kubectl config set-cluster lab --server="$server" --certificate-authority=/tmp/cluster-ca.crt --embed-certs=true >/dev/null
kubectl config set-credentials dispatcher --token="$token" >/dev/null
kubectl config set-context dispatcher --cluster=lab --user=dispatcher --namespace=busboard >/dev/null
kubectl config use-context dispatcher >/dev/null
echo "wrote $(pwd)/dispatcher.kubeconfig (a 24-hour token for system:serviceaccount:busboard:dispatcher)"
