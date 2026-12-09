# Busboard's web front for two kinds of CPU. Run: bash platforms.sh
docker buildx inspect multi >/dev/null 2>&1 || \
  docker buildx create --name multi --driver docker-container --driver-opt network=host --buildkitd-config buildkitd.toml
docker buildx build --builder multi --platform linux/amd64,linux/arm64 -t localhost:5000/busboard-web:1.0 --push web
