bash run.sh
docker rm -f memhog 2>/dev/null
docker run --name memhog --memory 64m --memory-swap 64m -v "$PWD":/app -w /app python:3.15-slim python memhog.py || true
