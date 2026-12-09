# Busboard API's software bill of materials. Run: bash sbom.sh
docker save busboard-api:1.0 -o /tmp/busboard-api.tar
docker run --rm --user "$(id -u)" --tmpfs /tmp:mode=1777 -e HOME=/tmp -v /tmp/busboard-api.tar:/in/api.tar:ro \
  -v "$PWD":/out anchore/syft:v1.57.2 docker-archive:/in/api.tar -o cyclonedx-json=/out/sbom.cdx.json
rm -f /tmp/busboard-api.tar
