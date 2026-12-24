# Busboard API, image busboard-api:0.3
FROM python:3.15-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY . .
EXPOSE 8080
# TODO (task clean_stop): make uvicorn itself process 1, so that it hears docker stop.
CMD uvicorn app.main:app --host 0.0.0.0 --port 8080
