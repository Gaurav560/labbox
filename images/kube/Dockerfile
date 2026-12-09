# labbox/kube: labbox/docker plus a one-node Kubernetes (k3s) for the Kubernetes course. Runs only under Sysbox
# (runtime: sysbox). k3s uses the machine's own Docker (--docker), so an image the learner builds with `docker build`
# runs in a pod as it is, with no registry. kubectl and helm work for the learner without sudo.
FROM labbox/docker:v1
USER root
ARG K3S_VERSION=v1.37.3+k3s1
ARG HELM_VERSION=v4.3.3
# socat: `kubectl port-forward` needs it on the node when k3s runs on Docker.
RUN apt-get update && apt-get install -y --no-install-recommends socat && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /usr/local/bin/k3s "https://github.com/k3s-io/k3s/releases/download/${K3S_VERSION}/k3s" \
    && chmod 755 /usr/local/bin/k3s \
    && curl -fsSL -o /usr/local/bin/kubectl "https://dl.k8s.io/release/${K3S_VERSION%%+*}/bin/linux/amd64/kubectl" \
    && chmod 755 /usr/local/bin/kubectl \
    && curl -fsSL "https://get.helm.sh/helm-${HELM_VERSION}-linux-amd64.tar.gz" | tar -xz -C /tmp \
    && mv /tmp/linux-amd64/helm /usr/local/bin/helm && rm -rf /tmp/linux-amd64
# Small and quiet: metrics-server for `kubectl top` (about 27 MiB), no ingress controller or Helm controller (Traefik and the
# Gateway API CRDs install from /opt/labbox/charts when a chapter needs them); pod and service addresses stay
# clear of the lab networks (10.88/16) and the inner Docker (10.250, 10.251).
COPY k3s-config.yaml /etc/rancher/k3s/config.yaml
COPY --chmod=644 kubeconfig.sh /etc/profile.d/kubeconfig.sh
ENV LABBOX_KUBE=1 KUBECONFIG=/etc/rancher/k3s/k3s.yaml
USER root
CMD ["/usr/local/bin/labbox-machine"]
