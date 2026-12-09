# Busboard API, image busboard-api:0.1
FROM python:3.15-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt
EXPOSE 8080
CMD uvicorn app.main:app --host 0.0.0.0 --port 8080
