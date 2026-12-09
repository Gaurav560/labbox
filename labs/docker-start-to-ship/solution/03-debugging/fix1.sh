# board-broken-1 will not stay up. Find out why (docker ps -a, docker logs, docker inspect), then write here the
# commands that replace it with a working one: same name, same port (8081), same folder. Run: bash fix1.sh
docker rm -f board-broken-1
docker run -d --name board-broken-1 -p 8081:8080 -v /workspace/03-debugging:/app -w /app python:3.15-slim python board.py
