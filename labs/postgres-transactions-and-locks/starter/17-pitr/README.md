# Chapter 17: the DELETE without a WHERE

Work in this folder (`cd 17-pitr`). The lesson gives every command.

TODO (task archive_on): start a continuous WAL archive into `wal/` with pg_receivewal (a replication slot named pitr,
running in the background), then take a base backup into `base/` with pg_basebackup.

TODO (task recover_point): run night.sql (the accident), restore base/ into restore/, recover it to the moment before
the DELETE on port 5433, and copy the wallets back into gridpay.
