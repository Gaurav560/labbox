# labbox/kubernetes-from-zero:v2 for "Kubernetes from zero" (Busboard). A machine with its own one-node Kubernetes (k3s
# on the machine's Docker, labbox/kube:v2, runtime: sysbox), plus Python and jq for the checks, which run inside it.
FROM labbox/kube:v2
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3 jq \
    && rm -rf /var/lib/apt/lists/*
# Chapter setups: busboard.sh builds Busboard as a chapter starts with it, the others plant a chapter's own faults.
# Learners may run them again by hand.
COPY --chmod=755 setup/ /lab/setup/
