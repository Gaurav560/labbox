# Runs the feed worker. Build it first: docker build -t busboard-feed:0.1 feed
docker rm -f feed 2>/dev/null
docker run -d --init --name feed busboard-feed:0.1
