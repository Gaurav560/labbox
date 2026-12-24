#!/usr/bin/env bash
# Used only by `labbox test-lab`: chapter 17, from the archive to the wallets copied back.
set -euo pipefail
mkdir -p wal
pg_receivewal -D wal --slot=pitr --create-slot
setsid nohup pg_receivewal -D wal --slot=pitr > receivewal.log 2>&1 < /dev/null &
sleep 1
pg_basebackup -D base -X stream -c fast
psql -q -o /dev/null -f night.sql
psql -qtAc "SELECT pg_switch_wal()" > /dev/null
sleep 2
target=$(psql -tAc "SELECT at + interval '1 second' FROM support_log WHERE action = 'before bulk fix'")
cp -a base /tmp/restore
cat >> /tmp/restore/postgresql.auto.conf <<CONF
restore_command = 'cp $PWD/wal/%f %p'
recovery_target_time = '$target'
recovery_target_action = 'promote'
CONF
touch /tmp/restore/recovery.signal
pg_ctl -D /tmp/restore -o "-p 5433 -c unix_socket_directories=/tmp" -l restore.log -w start
for _ in $(seq 1 30); do
  [ "$(psql -h 127.0.0.1 -p 5433 -tAc 'SELECT pg_is_in_recovery()' 2>/dev/null)" = "f" ] && break
  sleep 1
done
pg_dump -h 127.0.0.1 -p 5433 --data-only --table=wallets gridpay | psql -q gridpay
