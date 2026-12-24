#!/bin/sh
# Chapter 13 setup (as root): the lesson needs a database volume that already holds data, as chapter 12 leaves it. Whoever
# opens this chapter first (or after Reset lab) gets one here: Compose's own volume, with the stops table and route 1's
# stops. Safe to run again: a volume that exists is never touched.
set -e
export HOME=/root  # never leave root-owned files in the learner's ~/.docker
if docker volume inspect busboard_db-data >/dev/null 2>&1; then echo "busboard_db-data is already here."; exit 0; fi
docker volume create --label com.docker.compose.project=busboard --label com.docker.compose.volume=db-data busboard_db-data >/dev/null
docker rm -f seed-13 >/dev/null 2>&1 || true
docker run -d --name seed-13 -e POSTGRES_PASSWORD=busboard -v busboard_db-data:/var/lib/postgresql postgres:19-alpine >/dev/null
for i in $(seq 90); do docker exec seed-13 pg_isready -q -h 127.0.0.1 && break; sleep 1; done
docker exec -i seed-13 psql -q -v ON_ERROR_STOP=1 -U postgres <<'END'
CREATE TABLE IF NOT EXISTS stops (id serial PRIMARY KEY, route text NOT NULL, name text NOT NULL UNIQUE);
INSERT INTO stops (route, name) VALUES ('1', 'Railway Station'), ('1', 'Clock Tower'), ('1', 'Old Fort') ON CONFLICT (name) DO NOTHING;
END
docker stop seed-13 >/dev/null
docker rm seed-13 >/dev/null
echo "Made busboard_db-data with route 1's stops."
