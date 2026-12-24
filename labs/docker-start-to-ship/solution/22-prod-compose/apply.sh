docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker compose up -d --build --wait --quiet-pull 2>&1 | tail -5
docker compose --profile ops run --rm backup 2>&1 | tail -1
bash restore.sh 2>&1 | tail -3
