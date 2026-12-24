# labbox/evals-and-observability for "Evals and observability" (Ledgerline). Starts from the Forward Deployed Engineer
# image (Python 3.12, the OpenAI SDK, FastAPI, httpx, pydantic, pytest) and adds the eval and tracing tools, pinned, so
# every chapter and every check works without the internet.

# A small OpenTelemetry Collector with only the parts the course uses, instead of the contrib build with all of them.
FROM golang:1.27.5 AS collector
ENV GOTOOLCHAIN=auto CGO_ENABLED=0
RUN go install go.opentelemetry.io/collector/cmd/builder@v0.167.0
COPY warm/collector/builder-config.yaml /b/builder-config.yaml
RUN cd /b && builder --config builder-config.yaml --ldflags='-s -w'

FROM labbox/forward-deployed-engineer:v2
USER root
COPY warm/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --break-system-packages -r /tmp/requirements.txt && rm /tmp/requirements.txt
COPY --from=collector /out/otelcol-labbox /usr/local/bin/otelcol-labbox
# promtool tests alert rules (chapter 22). The course runs no Prometheus server: chapter 22 reads the Collector's own page.
ARG PROMETHEUS=3.17.0
RUN curl -fsSL https://github.com/prometheus/prometheus/releases/download/v$PROMETHEUS/prometheus-$PROMETHEUS.linux-amd64.tar.gz \
    | tar -xz -C /tmp prometheus-$PROMETHEUS.linux-amd64/promtool && mv /tmp/prometheus-$PROMETHEUS.linux-amd64/promtool /usr/local/bin/ \
    && rm -rf /tmp/prometheus-$PROMETHEUS.linux-amd64
# Ragas counts tokens with tiktoken, which downloads its tables on first use: fetch them now, for offline use. (Inspect AI
# was here until 9 December; no chapter used it, so it left the image.)
ENV TIKTOKEN_CACHE_DIR=/opt/tiktoken
RUN mkdir -p /opt/tiktoken && python3 -c "import tiktoken; [tiktoken.get_encoding(e) for e in ('o200k_base', 'cl100k_base')]" \
    && chmod -R a+rX /opt/tiktoken
# No telemetry from the eval libraries.
ENV RAGAS_DO_NOT_TRACK=true DEEPEVAL_TELEMETRY_OPT_OUT=1
# Ledgerline's replay server, its recorded corpus, the expert labels and the reference verdicts, read-only.
COPY warm/opt/ /opt/ledgerline/
COPY --chmod=755 warm/bin/ledgerline-replay warm/bin/phoenix-ui /usr/local/bin/
RUN chmod -R a+rX /opt/ledgerline
USER 1000
