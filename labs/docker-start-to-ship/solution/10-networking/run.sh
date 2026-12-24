# Busboard's three containers on one network. Build the API first: docker build -t busboard-api:0.6 api
# Then run this file: bash run.sh (it replaces the containers each time; the data stays in the volume).
docker rm -f db cache api
docker network rm -f busnet front
docker network create busnet
docker network create front
docker run -d --name db --network busnet -e POSTGRES_PASSWORD=busboard -v busnet-db:/var/lib/postgresql postgres:19-alpine
docker run -d --name cache --network busnet redis:8.12-alpine
docker run -d --name api --network busnet -p 8080:8080 busboard-api:0.6
docker network connect front api
