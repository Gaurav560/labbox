# The command that starts the Busboard prototype in a container. Write it here, then run: bash run.sh
docker rm -f board-proto 2>/dev/null
docker run -d --name board-proto --restart unless-stopped \
  -p 8080:8080 -v "$PWD":/app -w /app python:3.15-slim python board.py
