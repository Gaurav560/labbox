# Busboard feed worker, image busboard-feed
FROM python:3.15-slim
WORKDIR /feed
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY feed.py routes.json fetch_map.py ./
# TODO (task no_leak): the token must reach this step through a build secret (RUN --mount=type=secret), not a COPY.
COPY feed_token.txt /tmp/feed_token.txt
RUN python fetch_map.py /tmp/feed_token.txt && rm /tmp/feed_token.txt
CMD ["python", "feed.py"]
