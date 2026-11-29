# labbox/express-api:v2 for "Express, a real API" (Hivelog). Node 22 from labbox/node:v1.
FROM labbox/node:v1
USER root
# Every package the course uses lives in the image, so the lab and its checks work offline.
# /opt/labdeps/node_modules is found by require() through NODE_PATH, and by import through /node_modules.
# psql 19 from the PostgreSQL project's own apt repository, to match the Postgres 19 service.
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
    && curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc | gpg --dearmor -o /usr/share/keyrings/pgdg.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/pgdg.gpg] https://apt.postgresql.org/pub/repos/apt noble-pgdg main" \
       > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update && apt-get install -y --no-install-recommends postgresql-client-19 && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/labdeps /opt/npm-cache && cd /opt/labdeps && npm init -y >/dev/null \
    && npm install --cache /opt/npm-cache --omit=dev \
       express@5.3.0 pg@8.23.1 zod@4.6.7 helmet@8.3.0 pino@10.4.0 supertest@7.3.2 \
       express-rate-limit@8.7.5 cors@2.8.6 compression@1.8.2 autocannon@9.0.0 \
    && ln -s /opt/labdeps/node_modules /node_modules \
    && ln -s /opt/labdeps/node_modules/.bin/autocannon /usr/local/bin/autocannon \
    && chown -R 1000:1000 /opt/npm-cache
# The lab has no internet: npm works only from this cache (offline=true), and says so at once for anything else.
ENV NODE_PATH=/opt/labdeps/node_modules NPM_CONFIG_CACHE=/opt/npm-cache NPM_CONFIG_OFFLINE=true \
    NPM_CONFIG_AUDIT=false NPM_CONFIG_FUND=false
# Chapter setup scripts (chapters 11 on): build Hivelog's database.
COPY setup/ /lab/setup/
RUN chmod -R a+rX /lab
USER 1000
