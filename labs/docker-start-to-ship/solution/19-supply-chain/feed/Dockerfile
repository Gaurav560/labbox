# Busboard feed worker, image busboard-feed
FROM python:3.15-slim
WORKDIR /feed
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY feed.py routes.json fetch_map.py ./
# The token is mounted for this one step only, at /run/secrets/feed_token, and never written to a layer.
RUN --mount=type=secret,id=feed_token python fetch_map.py /run/secrets/feed_token
CMD ["python", "feed.py"]
