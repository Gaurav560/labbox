bash run.sh
for i in $(seq 60); do docker exec busdb pg_isready -U postgres -q && break; sleep 1; done
sleep 2
docker exec -i busdb psql -U postgres -q < stops.sql
bash run-ro.sh
