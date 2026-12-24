# Chapter 17: the DELETE without a WHERE

Work in this folder (`cd /workspace/17-pitr`). The lesson shows each tool on practice names first.

TODO (task archive_on): start a continuous WAL archive in `wal/` (a replication slot named pitr, still running when your
command returns), then take a base backup in `base/`, in the plain format.

TODO (task recover_point): run night.sql once (the accident). Recover a copy of `base/` in `/tmp/restore`, on port 5433, to
a moment before the DELETE, and copy the wallets back into gridpay.
