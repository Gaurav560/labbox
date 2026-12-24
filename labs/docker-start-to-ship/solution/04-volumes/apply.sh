bash run.sh
for i in $(seq 60); do docker exec busdb pg_isready -h 127.0.0.1 -q && break; sleep 1; done
docker exec -i busdb psql -U postgres -q < stops.sql
bash run-ro.sh
