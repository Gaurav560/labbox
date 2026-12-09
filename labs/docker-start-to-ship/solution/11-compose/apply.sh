docker rm -f api db cache board-proto 2>/dev/null
docker compose up -d --build --quiet-pull 2>&1 | tail -3
sleep 6
