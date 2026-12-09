# Busboard feed worker, image busboard-feed:0.1
FROM python:3.15-slim
WORKDIR /feed
COPY feed.py fetch.py ./
CMD ["python", "feed.py"]
