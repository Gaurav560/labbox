# Busboard's route operator, image busroute-operator:1.0.0 (chapter 23). Runs as a plain user; needs no shell tools.
FROM python:3.15-slim
RUN useradd --uid 10002 --no-create-home --shell /usr/sbin/nologin busroute
WORKDIR /operator
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install --no-cache-dir -r requirements.txt
COPY operator.py .
USER 10002
# --standalone: one copy, no peering objects; --namespace: only Busboard's routes
CMD ["kopf", "run", "--standalone", "--namespace=busboard", "--liveness=http://0.0.0.0:8080/healthz", "operator.py"]
