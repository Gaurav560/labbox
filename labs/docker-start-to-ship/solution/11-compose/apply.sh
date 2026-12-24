docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker rm -f api db cache
docker compose up -d --build --quiet-pull 2>&1 | tail -5
