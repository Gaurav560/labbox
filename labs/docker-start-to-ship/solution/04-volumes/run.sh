# Busboard's database. Write the command here, then run: bash run.sh
docker rm -f busdb 2>/dev/null
docker run -d --name busdb -e POSTGRES_PASSWORD=busboard -v busdb-data:/var/lib/postgresql postgres:19-alpine
