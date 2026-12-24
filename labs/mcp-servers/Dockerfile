# The MCP Inspector (chapter 9), the official tool for looking at a server by hand. It runs on Node.
FROM labbox/node:v2 AS inspector
USER root
RUN npm install -g @modelcontextprotocol/inspector@2.20.0

# labbox/mcp-servers for "Build MCP servers with Spring AI" and "MCP in production" (Opsdesk). Starts from the Spring AI image (Java 25, Maven, Spring
# Boot 4.2, Spring AI 2.1.1 and the MCP Java SDK 2.2.1 offline) and pre-fetches what this course adds: the MCP client
# starter, the SDK's test module, OAuth2 (resource server and a local authorization server), mcp-security and
# OpenTelemetry. Checks run with no network, so every dependency a chapter uses must be in warm/pom.xml.
FROM labbox/spring-ai:v2
# Fonts, so chapter 6's charts and screenshots can draw text with plain Java (java.awt needs fontconfig and a font).
USER root
RUN apt-get update && apt-get install -y --no-install-recommends fontconfig fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
USER 1000
COPY --chown=1000:1000 warm/ /tmp/warm/
# Each chapter's own pom too: Maven picks versions per dependency set, so one combined pom is not enough (gen.py writes
# warm/poms from the chapters). dependency:resolve as well: go-offline alone can settle on other versions than a real
# build does (okio 3.18.1 was missing in MCP in production's chapters 10 and 11).
RUN cd /tmp/warm && mvn -B -q dependency:go-offline && mvn -B -q package && mvn -B -q -o test \
    && for p in poms/*.xml; do mvn -B -q -f "$p" dependency:go-offline dependency:resolve || exit 1; done && rm -rf /tmp/warm
# From the first stage only Node itself and the Inspector, without npm and headers. Node 26 needs libatomic1 (images/node).
# The last command starts it once, so a build without something it needs fails here. It keeps secrets in memory: a lab
# machine has no system keychain.
USER root
COPY --from=inspector /opt/node/bin/node /usr/local/bin/node
COPY --from=inspector /opt/node/lib/node_modules/@modelcontextprotocol /opt/node/lib/node_modules/@modelcontextprotocol
RUN apt-get update && apt-get install -y --no-install-recommends libatomic1 && rm -rf /var/lib/apt/lists/* \
    && ln -s /opt/node/lib/node_modules/@modelcontextprotocol/inspector/clients/launcher/build/index.js /usr/local/bin/mcp-inspector \
    && mcp-inspector --version
ENV MCP_INSPECTOR_SECRET_STORE=memory
USER 1000
