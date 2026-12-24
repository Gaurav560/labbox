FROM labbox/java:v2
USER root
RUN apt-get update && apt-get install -y --no-install-recommends jq && rm -rf /var/lib/apt/lists/*
# One shared local Maven repository, filled at build time, so builds work offline (checks have no network).
RUN mkdir -p /opt/m2 && chown 1000:1000 /opt/m2 \
    && sed -i 's|<!-- localRepository|<localRepository>/opt/m2</localRepository>\n  <!-- localRepository|' /opt/maven/conf/settings.xml
COPY --chown=1000:1000 warm/ /tmp/warm/
USER 1000
# Fill it by running what learners run (package, test, install, dependency:tree, starting the app), first on one project
# with everything, then on each chapter's own set of dependencies. Then run it all again with -o: a missing file must
# break this build, not a learner's.
RUN cd /tmp/warm \
    && mvn -B -q clean install dependency:tree spring-boot:start spring-boot:stop \
    && for p in poms/*.xml; do mvn -B -q -f "$p" test-compile dependency:tree || exit 1; done \
    && mvn -B -q -o clean install dependency:tree spring-boot:start spring-boot:stop \
    && for p in poms/*.xml; do mvn -B -q -o -f "$p" test-compile dependency:tree || exit 1; done \
    && rm -rf /tmp/warm /opt/m2/com/shop
