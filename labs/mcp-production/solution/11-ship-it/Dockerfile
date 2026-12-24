# Opsdesk's container image (chapter 11): a host starts it and talks to it over standard input and output.
# Kaveri Cloud's pipeline builds it, on a computer that has Docker:
#   mvn clean package && docker build -t ghcr.io/kaveri-cloud/opsdesk:1.1.0 .
FROM eclipse-temurin:25-jre
# The registry reads this label to see who owns the image: it is Opsdesk's name in server.json.
LABEL io.modelcontextprotocol.server.name="cloud.kaveri/opsdesk"
WORKDIR /app
COPY target/opsdesk-*.jar opsdesk.jar
# The tool runbook_file reads the files in this folder (opsdesk.runbook-dir).
COPY runbooks runbooks
# Never run as root inside the container.
USER 10001
ENTRYPOINT ["java", "-jar", "opsdesk.jar", "--spring.profiles.active=stdio"]
