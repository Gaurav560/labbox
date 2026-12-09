# board-broken-2 runs, but the board cannot be reached on port 8082. Find out why, then write here the commands
# that replace it with a working one: same name, same port (8082), same folder. Run: bash fix2.sh
docker rm -f board-broken-2
docker run -d --name board-broken-2 -p 8082:8080 -e BIND=0.0.0.0 -v /workspace/03-debugging:/app -w /app python:3.15-slim python board.py
