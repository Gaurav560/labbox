# labbox/docker-start-to-ship:v1 for "Docker from zero to ship" (Busboard). A machine with its own Docker Engine
# (labbox/docker:v1, runtime: sysbox), plus Python and jq for the checks, which run inside this machine.
FROM labbox/docker:v1
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3 jq \
    && rm -rf /var/lib/apt/lists/*
# Chapter setups (planted broken containers and the like); learners may run them again by hand.
COPY --chmod=755 setup/ /lab/setup/
