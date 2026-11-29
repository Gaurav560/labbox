# labbox/postgres-transactions-and-locks:v2 for "Postgres on call" (Gridpay). Python 3.12 from labbox/python:v1.
FROM labbox/python:v1
USER root
# Postgres 19 from the PostgreSQL project's own apt repository, to match the db service: psql and pg_dump, and the
# server programs too (initdb, pg_ctl, pg_basebackup, pg_receivewal), because chapters 16 to 18 restore a backup,
# recover to a point in time and run a replica inside the workspace, with the en_US.UTF-8 locale the db service's
# databases use. PgBouncer for chapter 15.
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
    && curl -fsSL https://www.postgresql.org/media/keys/ACCC4CF8.asc | gpg --dearmor -o /usr/share/keyrings/pgdg.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/pgdg.gpg] https://apt.postgresql.org/pub/repos/apt noble-pgdg main" \
       > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && mkdir -p /etc/postgresql-common/createcluster.d \
    && echo "create_main_cluster = false" > /etc/postgresql-common/createcluster.d/no-main.conf \
    && apt-get install -y --no-install-recommends postgresql-19 postgresql-client-19 pgbouncer locales \
    && locale-gen en_US.UTF-8 \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --break-system-packages "psycopg[binary]==3.2.3"
ENV PATH=/usr/lib/postgresql/19/bin:$PATH
# Chapter setup scripts: run as root by LabBox, unreadable for the learner (they would spoil the incidents).
COPY setup/ /lab/setup/
RUN chmod -R go-rwx /lab
USER 1000
