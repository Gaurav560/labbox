# Busboard API's software bill of materials. Run: bash sbom.sh
docker save busboard-api:1.0 -o /tmp/busboard-api.tar
docker run --rm --user "$(id -u)" --tmpfs /tmp:mode=1777 -e HOME=/tmp -e SYFT_CHECK_FOR_APP_UPDATE=false \
  -v /tmp/busboard-api.tar:/in/api.tar:ro -v "$PWD":/out \
  anchore/syft:v1.58.0 docker-archive:/in/api.tar -o cyclonedx-json=/out/sbom.cdx.json
rm -f /tmp/busboard-api.tar
