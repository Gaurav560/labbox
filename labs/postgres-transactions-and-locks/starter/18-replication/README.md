# Chapter 18: a replica for the reports

Work in this folder (`cd 18-replication`). Port 5433 must be free: stop chapter 17's recovered server first
(`pg_ctl -D ../17-pitr/restore stop`). The lesson gives every command.

TODO (task replica_query): build a streaming replica of Gridpay's server in `replica/` (pg_basebackup with -R and a
slot named reports_replica), start it on port 5433, and query it.

TODO (task standby_feedback): long reports on the replica are cancelled by conflicts with recovery. Turn on
hot_standby_feedback on the replica, and reload it.
