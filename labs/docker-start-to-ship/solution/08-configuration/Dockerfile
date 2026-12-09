# Busboard API, image busboard-api:0.4
FROM python:3.15-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY . .
ENV BOARD_CITY=Varunpur BOARD_REFRESH_S=5
ARG VERSION=dev
LABEL org.opencontainers.image.version=$VERSION
ENV BUSBOARD_VERSION=$VERSION
EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
