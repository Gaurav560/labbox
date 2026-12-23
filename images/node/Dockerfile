# labbox/node: Node.js 26 LTS with npm (official binaries from nodejs.org).
FROM labbox/base:v1
USER root
# Node 26 needs libatomic1; the last command of the step starts node once, so a build without it fails here.
ARG NODE_VERSION=26.15.1
RUN apt-get update && apt-get install -y --no-install-recommends xz-utils libatomic1 && rm -rf /var/lib/apt/lists/* \
    && curl -fsSL "https://nodejs.org/dist/v${NODE_VERSION}/node-v${NODE_VERSION}-linux-x64.tar.xz" \
      | tar -xJ -C /opt && ln -s /opt/node-v${NODE_VERSION}-linux-x64 /opt/node \
    && /opt/node/bin/node --version
ENV PATH=/opt/node/bin:$PATH NPM_CONFIG_UPDATE_NOTIFIER=false
USER 1000
