docker build -q -t busboard-api:0.3 api >/dev/null
docker build -q -t busboard-feed:0.1 feed >/dev/null
bash run-feed.sh
