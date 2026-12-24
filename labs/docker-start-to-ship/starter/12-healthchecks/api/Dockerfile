# Busboard API. Three stages: build, test, run.

# 1. builder: the full Python image (compilers and all), installing the app's packages into a virtual environment.
FROM python:3.15 AS builder
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

# 2. test: the builder plus the test tools and the code; the build fails if a test fails.
FROM builder AS test
WORKDIR /app
COPY requirements-dev.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements-dev.txt
COPY . .
ENV BOARD_REFRESH_S=5
RUN pytest -q

# 3. runtime: the slim image, with only the virtual environment and the app.
FROM python:3.15-slim AS runtime
COPY --from=builder /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
WORKDIR /app
COPY app/ ./app/
ENV BOARD_CITY=Varunpur BOARD_REFRESH_S=5
ARG VERSION=dev
LABEL org.opencontainers.image.version=$VERSION
ENV BUSBOARD_VERSION=$VERSION
EXPOSE 8080
# TODO (task healthchecks): a healthcheck: can the API reach its database and its cache? Every 5 s, at most 3 s a try,
#   3 retries, 10 s of grace at the start.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
