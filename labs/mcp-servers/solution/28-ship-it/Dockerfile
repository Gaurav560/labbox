# Opsdesk's container image (chapter 28): the stdio server, as a registry's OCI package starts it.
# Build: mvn -q -o package -DskipTests && docker build -t ghcr.io/kaveri-cloud/opsdesk:1.1.0 .
FROM eclipse-temurin:21-jre
# The registry checks who owns the image: this label must be the server's name in server.json.
LABEL io.modelcontextprotocol.server.name="cloud.kaveri/opsdesk"
COPY target/opsdesk-*.jar /app/opsdesk.jar
# Never run as root inside the container.
USER 10001
ENTRYPOINT ["java", "-jar", "/app/opsdesk.jar", "--spring.profiles.active=stdio"]
