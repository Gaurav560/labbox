# Busboard API, image busboard-api:1.2.0. Three stages: build, test, run.

# 1. builder: the full Python image (compilers and all), installing the app's packages into a virtual environment.
FROM python:3.15 AS builder
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

# 2. test: the builder plus the test tools and the code. A normal build skips this stage, because the last one takes
#    nothing from it. To run the tests: docker build --target test . (it fails when a test fails)
FROM builder AS test
WORKDIR /app
COPY requirements-dev.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements-dev.txt
COPY . .
ENV BOARD_REFRESH_S=5
RUN pytest -q

# 3. runtime: the slim image, with only the virtual environment and the app.
FROM python:3.15-slim AS runtime
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin busboard
COPY --from=builder /opt/venv /opt/venv
# pip is for building, not running: out of the image, with the old setuptools code it carries.
RUN pip uninstall --yes --quiet pip && /opt/venv/bin/python -m pip uninstall --yes --quiet pip
ENV PATH=/opt/venv/bin:$PATH
WORKDIR /app
COPY app/ ./app/
ENV BOARD_CITY=Varunpur BOARD_REFRESH_S=5
ARG VERSION=dev
LABEL org.opencontainers.image.version=$VERSION
ARG SOURCE=unknown
ARG REVISION=unknown
LABEL org.opencontainers.image.source=$SOURCE org.opencontainers.image.revision=$REVISION
ENV BUSBOARD_VERSION=$VERSION
EXPOSE 8080
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=2)"]
USER 10001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080", "--no-access-log"]
