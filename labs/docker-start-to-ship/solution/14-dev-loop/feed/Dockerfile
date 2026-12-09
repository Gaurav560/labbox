# Busboard feed worker, image busboard-feed
FROM python:3.15-slim
WORKDIR /feed
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY feed.py routes.json ./
CMD ["python", "feed.py"]
