# Busboard API, image busboard-api:0.4
FROM python:3.15-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY . .
# TODO (task env_config): defaults for BOARD_CITY (Varunpur) and BOARD_REFRESH_S (5), so the image runs with no -e.
# TODO (task version_label): a build argument VERSION (default dev), recorded as the label
#   org.opencontainers.image.version and as the environment variable BUSBOARD_VERSION.
EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
