# labbox/sql-from-zero:v2 for "SQL from zero" (Safar, a bus ticket booking app).
FROM labbox/python:v2
USER root
# psql 19 from the PostgreSQL project's own apt repository, to match the Postgres 19 service (Ubuntu's own is psql 16).
RUN curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc -o /usr/share/keyrings/pgdg.asc \
    && echo "deb [signed-by=/usr/share/keyrings/pgdg.asc] https://apt.postgresql.org/pub/repos/apt noble-pgdg main" \
       > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update && apt-get install -y --no-install-recommends postgresql-client-19 && rm -rf /var/lib/apt/lists/*
# Chapter setup scripts: run as root by LabBox, unreadable for the learner.
COPY setup/ /lab/setup/
# restore.sql is in every learner's /workspace too: one file makes Safar's tables, for the setup and for the learner.
COPY starter/restore.sql /lab/setup/restore.sql
RUN chmod -R go-rwx /lab
USER 1000
