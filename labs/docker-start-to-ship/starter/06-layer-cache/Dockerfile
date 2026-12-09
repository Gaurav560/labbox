# Busboard API, image busboard-api:0.2
FROM python:3.15-slim
WORKDIR /app
# TODO (task cache_order): copy only requirements.txt first and install it, and copy the rest after, so a change to
#   the code does not install every package again.
COPY . .
RUN pip install --no-cache-dir -r requirements.txt
# TODO (task cache_mount): give the pip step a cache mount at /root/.cache/pip (and let pip use its cache).
EXPOSE 8080
CMD uvicorn app.main:app --host 0.0.0.0 --port 8080
