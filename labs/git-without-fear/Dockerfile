# Stage 1: Git from its own source, version and checksum pinned (the checksum is the one in kernel.org's
# sha256sums.asc). Ubuntu 24.04 has Git 2.43, from 2023; the git-core archive for Ubuntu is several releases behind and
# deletes old ones, so a pin there would not last. The options leave out what this course never uses: translations,
# the graphical tools, and the parts written in Perl, Python and Rust.
FROM labbox/base:v1 AS git
USER root
ARG GIT_VERSION=2.98.0
ARG GIT_SHA256=e47d8a27b093a7f1c3bb7dd0b11af9a9f187b14b62349033f45e7e3c7ad15725
RUN apt-get update && apt-get install -y --no-install-recommends \
      gcc make xz-utils libc6-dev libcurl4-gnutls-dev libexpat1-dev libpcre2-dev zlib1g-dev
RUN mkdir /src && cd /src \
    && curl -fsSLO --retry 8 --retry-delay 3 --retry-all-errors \
         "https://mirrors.edge.kernel.org/pub/software/scm/git/git-$GIT_VERSION.tar.xz" \
    && echo "$GIT_SHA256  git-$GIT_VERSION.tar.xz" | sha256sum -c - \
    && tar -xJf "git-$GIT_VERSION.tar.xz" --strip-components=1 \
    && make -j"$(nproc)" prefix=/usr/local sysconfdir=/etc NO_RUST=1 NO_GETTEXT=1 NO_TCLTK=1 NO_PYTHON=1 NO_PERL=1 \
         NO_OPENSSL=1 USE_LIBPCRE=1 INSTALL_SYMLINKS=1 INSTALL_STRIP=-s DESTDIR=/out all install

FROM labbox/base:v1
USER root
COPY --from=git /out/usr/local/ /usr/local/
# Chapter setup scripts: they run as the learner (setup_user: learner) and only build the practice repositories.
COPY setup/ /lab/setup/
RUN chmod -R a+rX /lab && git --version
# The learner's own Git settings. They belong to the learner: no setup overwrites them.
COPY --chown=1000:1000 setup/learner.gitconfig /home/learner/.gitconfig
USER 1000
