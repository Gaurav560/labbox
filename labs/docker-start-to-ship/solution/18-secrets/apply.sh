rm -f feed/feed_token.txt
docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker compose up -d --build --wait --quiet-pull 2>&1 | grep -vE "^#|^ *$" | tail -15
rm -rf /tmp/leaky && mkdir -p /tmp/leaky && docker save busboard-feed:leaky | tar -x -C /tmp/leaky
for l in /tmp/leaky/blobs/sha256/*; do tar -xOf "$l" feed/feed_token.txt 2>/dev/null; done | head -1 > /tmp/leaky/token
printf '# TODO (task recover_token): the token inside busboard-feed:leaky, on the line below.\n' > token.txt
cat /tmp/leaky/token >> token.txt; rm -rf /tmp/leaky
docker image inspect busboard-feed:2.2 >/dev/null
