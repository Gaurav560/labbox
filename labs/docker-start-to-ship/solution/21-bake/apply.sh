docker inspect registry >/dev/null 2>&1 || docker run -d --name registry --restart unless-stopped -p 5000:5000 -v registry-data:/var/lib/registry registry:3 >/dev/null
docker buildx bake >/dev/null 2>&1
bash platforms.sh >/dev/null 2>&1
