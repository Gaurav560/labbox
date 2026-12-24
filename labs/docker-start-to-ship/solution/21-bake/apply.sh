docker rm -f registry
docker run -d --name registry --restart unless-stopped -p 5000:5000 -v registry-data:/var/lib/registry registry:3
curl -s --retry 5 --retry-all-errors localhost:5000/v2/; echo
docker buildx bake 2>&1 | tail -3
bash platforms.sh 2>&1 | tail -3
