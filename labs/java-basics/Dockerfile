FROM labbox/java:v2
USER root
# One shared local Maven repository, filled at build time, so chapters 17 and 18 (folders 17-packages-and-maven and
# 18-testing) build offline: learners' machines and checks have no internet.
RUN mkdir -p /opt/m2 && chown 1000:1000 /opt/m2 \
    && sed -i 's|<!-- localRepository|<localRepository>/opt/m2</localRepository>\n  <!-- localRepository|' /opt/maven/conf/settings.xml
COPY --chown=1000:1000 warm/ /tmp/warm/
USER 1000
RUN cd /tmp/warm && mvn -B -q dependency:go-offline && mvn -B -q package && mvn -B -q -o clean test \
    && mvn -B -q -o package && java -jar target/warm.jar
# Learners who started before December 2026 keep their own pom.xml (a new starter file never overwrites theirs). It asks
# for older versions, so those are in the repository too, and their projects go on building.
RUN cd /tmp/warm/before && mvn -B -q package && mvn -B -q -o clean package && java -jar target/warm.jar && rm -rf /tmp/warm
