# labbox/docker-start-to-ship:v1 for "Docker from zero to ship" (Busboard). A machine with its own Docker Engine
# (labbox/docker:v1, runtime: sysbox), plus Python and jq for the checks, which run inside this machine.
# Base of 9 December, night: localhost:5000 is a plain-HTTP local registry (chapter 20).
FROM labbox/docker:v1
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3 jq \
    && rm -rf /var/lib/apt/lists/*
# Chapter 19: Trivy, pinned and checked against its published checksum (its March 2026 compromise is in the lesson), with
# its vulnerability database downloaded now, because lab machines cannot reach its servers. The database is frozen at
# build time, so scans give the same answer until the image is rebuilt. About 1.9 GB, shared by every machine.
ARG TRIVY_VERSION=0.77.0
ARG TRIVY_SHA256=c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6
RUN curl -fsSL -o /tmp/trivy.tgz "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/trivy_${TRIVY_VERSION}_Linux-64bit.tar.gz" \
    && echo "${TRIVY_SHA256}  /tmp/trivy.tgz" | sha256sum -c - \
    && tar -xzf /tmp/trivy.tgz -C /usr/local/bin trivy && rm /tmp/trivy.tgz \
    && trivy image --download-db-only --cache-dir /opt/trivy-cache --quiet \
    && chmod -R a+rX /opt/trivy-cache
ENV TRIVY_CACHE_DIR=/opt/trivy-cache TRIVY_SKIP_DB_UPDATE=true TRIVY_SKIP_JAVA_DB_UPDATE=true TRIVY_OFFLINE_SCAN=true \
    TRIVY_CACHE_BACKEND=memory TRIVY_DISABLE_VEX_NOTICE=true
# Chapter setups (planted broken containers and the like); learners may run them again by hand.
COPY --chmod=755 setup/ /lab/setup/
