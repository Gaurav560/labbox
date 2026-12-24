docker compose build api 2>&1 | tail -3
bash push.sh 2>&1 | tail -3
d=$(curl -sI -H "Accept: application/vnd.docker.distribution.manifest.v2+json" localhost:5000/v2/busboard-api/manifests/1.0.0 | tr -d '\r' | awk -F': ' 'tolower($1)=="docker-content-digest"{print $2}')
cat > compose.prod.yaml <<YAML
# Production: the exact images that were tested, by digest, never rebuilt on the server.
# Use: docker compose -f compose.yaml -f compose.prod.yaml up -d --wait
services:
  api:
    image: localhost:5000/busboard-api@$d
    build: !reset null
YAML
docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker compose -f compose.yaml -f compose.prod.yaml up -d --wait --quiet-pull 2>&1 | tail -5
