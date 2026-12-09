docker compose up -d --build --wait --quiet-pull >/dev/null 2>&1
docker compose --profile ops run --rm backup >/dev/null 2>&1
bash restore.sh >/dev/null 2>&1
