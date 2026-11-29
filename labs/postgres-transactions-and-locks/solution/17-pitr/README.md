# Chapter 17: the DELETE without a WHERE

    mkdir -p wal
    pg_receivewal -D wal --slot=pitr --create-slot
    setsid nohup pg_receivewal -D wal --slot=pitr > receivewal.log 2>&1 < /dev/null &
    pg_basebackup -D base -X stream -c fast
    psql -f night.sql
    psql -c "SELECT pg_switch_wal()"
    cp -a base restore
    # restore_command, recovery_target_time (one second after 'before bulk fix'), recovery_target_action = 'promote'
    # appended to restore/postgresql.auto.conf; then:
    touch restore/recovery.signal
    pg_ctl -D restore -o "-p 5433 -c unix_socket_directories=/tmp" -l restore.log -w start
    pg_dump -h 127.0.0.1 -p 5433 --data-only --table=wallets gridpay | psql gridpay
