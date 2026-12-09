docker rm -f board-proto 2>/dev/null
docker build -q --build-arg VERSION=0.6.0 -t busboard-api:0.6 api >/dev/null
bash run.sh
for i in $(seq 60); do docker exec db pg_isready -U postgres -q && break; sleep 1; done
sleep 2
docker exec -i db psql -U postgres -q < stops.sql
