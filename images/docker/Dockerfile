# labbox/docker: a lab machine with its own Docker Engine, for the Docker and Kubernetes courses. It only runs under
# Sysbox (workspace.runtime: sysbox), where root inside is an unprivileged user on the host (deploy/SYSBOX.md).
# The learner is in the docker group: `docker` works without sudo, inside this machine only.
FROM labbox/base:v1
USER root
ARG DOCKER_VERSION=5:29.10.2-1~ubuntu.24.04~noble
RUN apt-get update && apt-get install -y --no-install-recommends gnupg iproute2 iptables \
    && install -m 0755 -d /etc/apt/keyrings \
    && curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc \
    && echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable" \
       > /etc/apt/sources.list.d/docker.list \
    && apt-get update && apt-get install -y --no-install-recommends \
       "docker-ce=$DOCKER_VERSION" "docker-ce-cli=$DOCKER_VERSION" containerd.io docker-buildx-plugin docker-compose-plugin \
    && rm -rf /var/lib/apt/lists/* \
    && usermod -aG docker learner
# The inner Docker's networks stay clear of the lab networks (10.88.0.0/16) and of the host's 172.17; it pulls through
# the shared Docker Hub cache (http://mirror:5000, backend/app/services.py), straight from Docker Hub if that is down.
COPY daemon.json /etc/docker/daemon.json
COPY --chmod=755 labbox-machine /usr/local/bin/labbox-machine
COPY --chmod=644 labbox-ready.sh /etc/profile.d/labbox-ready.sh
# PID 1 runs as root (inside the user namespace) to start dockerd; terminals and VS Code run as learner.
USER root
CMD ["/usr/local/bin/labbox-machine"]
