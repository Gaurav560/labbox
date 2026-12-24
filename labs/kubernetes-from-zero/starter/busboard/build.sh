#!/usr/bin/env bash
# Build Busboard's three images on this machine's Docker, where Kubernetes (k3s) finds them without a registry.
#   bash build.sh            api 1.1.0, feed 2.2 and web 1.1.0
#   bash build.sh api 1.2.0  one image, at another version
set -euo pipefail
cd "$(dirname "$0")"
build_api()  { docker build -t "busboard-api:$1" --build-arg "VERSION=$1" api; }
build_feed() { docker build -t "busboard-feed:$1" --secret id=feed_token,src=secrets/feed_token.txt feed; }
build_web()  { docker build -t "busboard-web:$1" web; }
if [ $# -eq 2 ]; then
  "build_$1" "$2"
else
  build_api 1.1.0; build_feed 2.2; build_web 1.1.0
fi
echo; echo "Busboard's images on this machine:"
docker images --format '{{.Repository}}:{{.Tag}}  {{.Size}}' | grep '^busboard-' | sort
