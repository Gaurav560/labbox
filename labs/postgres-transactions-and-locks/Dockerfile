# labbox/postgres-transactions-and-locks:v3 for "Postgres on call" (Gridpay).
# Built on the official postgres:19 image, the same Debian and C library as the db service: a base backup restored
# here (chapters 17 and 18) sorts text exactly as the server does, so no collation version mismatch.
FROM postgres:19
USER root
ENV DEBIAN_FRONTEND=noninteractive
# What labbox/base gives every lab machine: a few tools, the learner (uid 1000) and the lab helper.
# Then psql, pg_dump, pgbench and the server programs (already in this image), PgBouncer for chapter 15, and Python
# with psycopg for the chapters' scripts and the checks.
RUN apt-get update && apt-get install -y --no-install-recommends \
      bash ca-certificates curl git less nano procps vim-tiny pgbouncer python3 python3-pip \
    && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir --break-system-packages "psycopg[binary]==3.3.11" \
    && useradd -m -u 1000 -s /bin/bash learner
COPY --from=labbox/base:v1 /usr/local/bin/lab /usr/local/bin/lab
ENV PATH=/usr/lib/postgresql/19/bin:$PATH PS1="\[\e[32m\]learner\[\e[0m\]:\[\e[34m\]\w\[\e[0m\]$ "
# The learner's terminal is a login shell, and Debian's /etc/profile gives a login shell a PATH of its own: without this
# file it finds neither PgBouncer (chapter 15) nor pg_ctl (17 and 18). Ubuntu, under the other labs, has no such line.
RUN echo 'PATH=/usr/lib/postgresql/19/bin:/usr/local/sbin:$PATH:/usr/sbin:/sbin' > /etc/profile.d/labbox-path.sh
# Chapter setup scripts: run as root by LabBox, unreadable for the learner (they would spoil the incidents).
COPY setup/ /lab/setup/
RUN chmod -R go-rwx /lab
ENTRYPOINT []
USER 1000
WORKDIR /workspace
CMD ["sleep", "infinity"]
