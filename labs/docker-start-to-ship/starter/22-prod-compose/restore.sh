# Prove the newest backup works: restore it into a scratch Postgres, compare with the live one. Run: bash restore.sh
# TODO (task backup_restore): start a throwaway postgres:19-alpine named restore-test, wait until it is ready, copy the
#   newest backups/*.dump into it and pg_restore it, then print the number of stops in both databases and remove it.
