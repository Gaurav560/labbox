# Busboard's three containers on one network. Build the API first: docker build -t busboard-api:0.6 api
# Then run this file: bash run.sh (it replaces the containers each time; the data stays in the volume).
docker rm -f db cache api 2>/dev/null
# TODO (task wire_by_name): create the network busnet (docker network create; it is fine if it exists), then run
#   db (postgres:19-alpine, POSTGRES_PASSWORD=busboard, volume busnet-db at /var/lib/postgresql),
#   cache (redis:8.6-alpine) and api (busboard-api:0.6), all in the background and all on busnet.
# TODO (task publish_only_api): publish only the API's port 8080. The database and the cache publish nothing.
