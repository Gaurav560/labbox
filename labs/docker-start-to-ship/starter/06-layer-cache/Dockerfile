# Busboard API, image busboard-api:0.2
FROM python:3.15-slim
WORKDIR /app
# TODO (task cache_order): change the order below, so that a change to the code does not install every package again.
COPY . .
RUN pip install --no-cache-dir -r requirements.txt
# TODO (task cache_mount): let pip keep its downloads between builds, outside the image.
EXPOSE 8080
CMD uvicorn app.main:app --host 0.0.0.0 --port 8080
