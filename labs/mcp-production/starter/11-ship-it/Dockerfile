# Opsdesk's container image (chapter 11): the stdio server, as a registry's OCI package starts it.
# Build: mvn -q -o package -DskipTests && docker build -t ghcr.io/kaveri-cloud/opsdesk:1.1.0 .
FROM eclipse-temurin:21-jre
# TODO (task server_json): the registry checks who owns an image by this label: the server's name from server.json.
COPY target/opsdesk-*.jar /app/opsdesk.jar
# Never run as root inside the container.
USER 10001
ENTRYPOINT ["java", "-jar", "/app/opsdesk.jar", "--spring.profiles.active=stdio"]
