# Busboard API, image busboard-api:0.3
FROM python:3.15-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY . .
EXPOSE 8080
# TODO (task clean_stop): the exec form, so uvicorn itself is process 1 and hears docker stop.
CMD uvicorn app.main:app --host 0.0.0.0 --port 8080
