FROM labbox/python:v2
USER root
RUN pip install --no-cache-dir --break-system-packages fastapi==0.168.4 "uvicorn[standard]==0.58.0" redis==8.2.1
# redis-cli and redis-benchmark from the same official image as the lab's servers (lab.yaml), so tools and servers are
# one version. redis-server too: in chapter 15 the learner starts, kills and restarts a small Redis of their own.
COPY --from=redis:8.12.2 /usr/local/bin/redis-server /usr/local/bin/redis-cli /usr/local/bin/redis-benchmark /usr/bin/
# redis-cli talks to the lab's Redis (the service named redis) without typing -h every time.
RUN printf '#!/bin/sh\nexec /usr/bin/redis-cli -h "${REDIS_HOST:-redis}" "$@"\n' > /usr/local/bin/redis-cli \
    && chmod 755 /usr/local/bin/redis-cli
# The same for redis-benchmark (chapter 1 and 13 measure the lab's Redis).
RUN printf '#!/bin/sh\nexec /usr/bin/redis-benchmark -h "${REDIS_HOST:-redis}" "$@"\n' > /usr/local/bin/redis-benchmark \
    && chmod 755 /usr/local/bin/redis-benchmark
# basket-data <chapter> loads a chapter's data: LabBox runs it on the first visit (through /lab/setup), and the learner
# runs it to get the data back after a slip or a restart, without Reset lab.
COPY setup/basket-data /usr/local/bin/basket-data
COPY setup/ /lab/setup/
RUN chmod 755 /usr/local/bin/basket-data && chmod -R go-rwx /lab
USER 1000
