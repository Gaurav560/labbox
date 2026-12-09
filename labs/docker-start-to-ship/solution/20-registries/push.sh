# Ship Busboard's API to this machine's registry. Run: bash push.sh
docker inspect registry >/dev/null 2>&1 || \
  docker run -d --name registry --restart unless-stopped -p 5000:5000 -v registry-data:/var/lib/registry registry:3
docker tag busboard-api:1.0 localhost:5000/busboard-api:1.0.0
docker tag busboard-api:1.0 localhost:5000/busboard-api:1.0
docker push localhost:5000/busboard-api:1.0.0
docker push localhost:5000/busboard-api:1.0
