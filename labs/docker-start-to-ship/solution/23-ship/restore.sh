# Prove the newest backup works: restore it into a scratch Postgres, compare with the live one. Run: bash restore.sh
set -e
dump=$(ls -t backups/*.dump | head -1)
docker rm -f restore-test >/dev/null 2>&1 || true
docker run -d --name restore-test -e POSTGRES_PASSWORD=scratch postgres:19-alpine >/dev/null
until docker exec restore-test pg_isready -U postgres -q; do sleep 1; done; sleep 2
docker cp "$dump" restore-test:/tmp/restore.dump
docker exec restore-test pg_restore -U postgres -d postgres /tmp/restore.dump
echo "backup $dump"
echo "live:     $(docker exec busboard-db-1 psql -U postgres -tAc 'SELECT count(*) FROM stops') stops"
echo "restored: $(docker exec restore-test psql -U postgres -tAc 'SELECT count(*) FROM stops') stops"
docker rm -f restore-test >/dev/null
