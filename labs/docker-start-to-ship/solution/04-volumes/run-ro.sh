# The board with a read-only file system. Write the command here, then run: bash run-ro.sh
docker rm -f board-ro 2>/dev/null
docker run -d --name board-ro -p 8084:8080 --read-only --tmpfs /tmp:size=16m \
  -v "$PWD":/app:ro -w /app python:3.15-slim python board.py
