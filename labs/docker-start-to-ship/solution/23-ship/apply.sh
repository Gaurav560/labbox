docker pull -q python:3.15 >/dev/null
docker pull -q python:3.15-slim >/dev/null
full=$(docker image inspect -f '{{index .RepoDigests 0}}' python:3.15)
slim=$(docker image inspect -f '{{index .RepoDigests 0}}' python:3.15-slim)
sed -i "s|^FROM python:3.15 AS builder|FROM python:3.15@${full#*@} AS builder|; s|^FROM python:3.15-slim AS runtime|FROM python:3.15-slim@${slim#*@} AS runtime|" api/Dockerfile
docker inspect registry >/dev/null 2>&1 || docker run -d --name registry --restart unless-stopped -p 5000:5000 -v registry-data:/var/lib/registry registry:3 >/dev/null
docker compose build -q api >/dev/null 2>&1
docker tag busboard-api:1.0.0 localhost:5000/busboard-api:1.0.0
docker push -q localhost:5000/busboard-api:1.0.0 >/dev/null
sleep 1
d=$(curl -sI -H "Accept: application/vnd.docker.distribution.manifest.v2+json" localhost:5000/v2/busboard-api/manifests/1.0.0 | tr -d '\r' | awk -F': ' 'tolower($1)=="docker-content-digest"{print $2}')
cat > compose.prod.yaml <<YAML
# Production: the exact images that were tested, by digest, never rebuilt on the server.
# Use: docker compose -f compose.yaml -f compose.prod.yaml up -d --wait
services:
  api:
    image: localhost:5000/busboard-api@$d
    build: !reset null
YAML
docker compose -f compose.yaml -f compose.prod.yaml up -d --wait --quiet-pull >/dev/null 2>&1
docker compose --profile ops run --rm backup >/dev/null 2>&1
true
