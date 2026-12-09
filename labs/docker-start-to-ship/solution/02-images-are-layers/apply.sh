# What a learner does by hand in chapter 2, done by script (the answers differ on every machine as the image changes).
docker pull -q python:3.15-slim >/dev/null
d=$(docker image inspect -f '{{index .RepoDigests 0}}' python:3.15-slim)
printf '%s\n' "# Busboard's base images, pinned to exact bytes. One line per image: name:tag@sha256:digest" \
  "python:3.15-slim@${d#*@}" > pins.txt
rm -rf /tmp/py && mkdir -p /tmp/py && docker save python:3.15-slim | tar -x -C /tmp/py
for l in /tmp/py/blobs/sha256/*; do
  tar -tf "$l" 2>/dev/null | grep -qx usr/local/bin/python3.15 && basename "$l"
done > layer.txt
rm -rf /tmp/py
