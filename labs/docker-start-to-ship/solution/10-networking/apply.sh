docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker build -q --build-arg VERSION=0.6.0 -t busboard-api:0.6 api
bash run.sh
for i in $(seq 60); do docker exec db pg_isready -h 127.0.0.1 && break; sleep 1; done
docker exec -i db psql -U postgres -q < stops.sql
