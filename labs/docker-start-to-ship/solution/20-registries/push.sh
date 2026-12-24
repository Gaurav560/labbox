# Ship Busboard's API to this machine's registry. Run: bash push.sh
docker rm -f registry
docker run -d --name registry --restart unless-stopped -p 5000:5000 -v registry-data:/var/lib/registry registry:3
curl -s --retry 5 --retry-all-errors localhost:5000/v2/; echo
for tag in 1.0.0 1.0; do
  docker tag busboard-api:1.0 localhost:5000/busboard-api:$tag
  docker push localhost:5000/busboard-api:$tag
done
