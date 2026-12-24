docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker compose up -d --build --wait --quiet-pull 2>&1 | tail -5
docker pull -q anchore/syft:v1.58.0
bash sbom.sh
