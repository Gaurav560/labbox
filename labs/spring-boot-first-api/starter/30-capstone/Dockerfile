# 1. Build the jar, on an image that has Maven and a JDK
FROM maven:3.9-eclipse-temurin-25 AS build
WORKDIR /src
COPY pom.xml .
RUN mvn -q dependency:go-offline
COPY src src
RUN mvn -q package -DskipTests

# 2. The image for the server: Java to run it, and the jar
FROM eclipse-temurin:25-jre
WORKDIR /app
COPY --from=build /src/target/capstone.jar app.jar
USER 1000
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
