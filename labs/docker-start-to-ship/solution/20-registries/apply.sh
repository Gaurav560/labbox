docker compose build -q api >/dev/null 2>&1
bash push.sh >/dev/null 2>&1
sleep 1
d=$(curl -sI -H "Accept: application/vnd.docker.distribution.manifest.v2+json" localhost:5000/v2/busboard-api/manifests/1.0.0 | tr -d '\r' | awk -F': ' 'tolower($1)=="docker-content-digest"{print $2}')
cat > compose.prod.yaml <<YAML
# Production: the exact images that were tested, by digest, never rebuilt on the server.
# Use: docker compose -f compose.yaml -f compose.prod.yaml up -d
services:
  api:
    image: localhost:5000/busboard-api@$d
    build: !reset null
YAML
