FROM labbox/python:v2
USER root
# The base image is "minimized": no manual pages. Linux on call teaches `man`, so bring them back, and add the
# everyday tools the course uses (tree, file, lsof, ss from iproute2, jq, zip, htop, killall and pstree from psmisc, nc,
# and shellcheck, which chapter 10 runs on the learner's own scripts). systemd does not run in a lab machine: it is here for
# `systemd-analyze verify`, with which chapter 14 lets systemd itself read the learner's unit file.
RUN rm -f /etc/dpkg/dpkg.cfg.d/excludes \
 && apt-get update \
 && apt-get install -y --no-install-recommends man-db manpages tree file lsof iproute2 jq zip unzip htop psmisc netcat-openbsd shellcheck systemd \
 && apt-get install -y --reinstall --no-install-recommends coreutils grep sed findutils procps tar gzip util-linux bash \
 && if [ -f /usr/bin/man.REAL ]; then rm -f /usr/bin/man && dpkg-divert --quiet --remove --rename /usr/bin/man; fi \
 && mandb -q \
 && rm -rf /var/lib/apt/lists/*
# Chapter 14: supercronic runs crontab lines as a normal user, without the cron service, so a learner sees a job run.
ARG SUPERCRONIC_VERSION=0.2.52
ARG SUPERCRONIC_SHA256=e618162b8c48b42027460defcfebf68349011c99c65e263a9965623a035be48f
RUN curl -fsSL -o /usr/local/bin/supercronic "https://github.com/aptible/supercronic/releases/download/v${SUPERCRONIC_VERSION}/supercronic-linux-amd64" \
 && echo "${SUPERCRONIC_SHA256}  /usr/local/bin/supercronic" | sha256sum -c - \
 && chmod 755 /usr/local/bin/supercronic
# Chapter setup scripts: they run as the learner (setup_user: learner) and build each chapter's folder. A learner can run
# one again by hand to get a chapter's practice files back (Check says so), without resetting the whole lab.
COPY setup/ /lab/setup/
COPY starter/09-disk-full/server /lab/files/09-disk-full/server
RUN chmod -R a+rX /lab
USER 1000
