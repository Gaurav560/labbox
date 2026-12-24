# Busboard's three containers on one network. Build the API first: docker build -t busboard-api:0.6 api
# Then run this file: bash run.sh (it replaces the containers each time; the data stays in the volume).
docker rm -f db cache api
# TODO (task wire_by_name): the network busnet, made so that this script also works the second time. Then three containers on
#   it, all in the background: db (postgres:19-alpine, password busboard, data in the volume busnet-db), cache
#   (redis:8.12-alpine) and api (busboard-api:0.6, reachable from outside on port 8080).
# TODO (task publish_only_api): only the API may be reachable from outside. Look at every line above, then delete this one.
