# Chapter 17: the DELETE without a WHERE

The archive, then the base backup:

    mkdir -p wal
    pg_receivewal --create-slot --slot=pitr
    setsid nohup pg_receivewal -D wal --slot=pitr > receivewal.log 2>&1 < /dev/null &
    pg_basebackup -D base -X stream -c fast

The accident, and the end of its WAL segment:

    psql -f night.sql
    psql -c "SELECT pg_switch_wal()"

The recovery, with the target one second after the log's 'before bulk fix':

    target=$(psql -tAc "SELECT at + interval '1 second' FROM support_log WHERE action = 'before bulk fix'")
    cp -a base /tmp/restore
    cat >> /tmp/restore/postgresql.auto.conf <<EOF
    restore_command = 'cp /workspace/17-pitr/wal/%f %p'
    recovery_target_time = '$target'
    recovery_target_action = 'promote'
    EOF
    touch /tmp/restore/recovery.signal
    pg_ctl -D /tmp/restore -o "-p 5433 -c unix_socket_directories=/tmp" -l restore.log -w start

The wallets, back into gridpay:

    pg_dump -h 127.0.0.1 -p 5433 --data-only --table=wallets gridpay | psql gridpay
