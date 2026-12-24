# Chapter 18: a replica for the reports

Work in this folder (`cd /workspace/18-replication`). Port 5433 must be free. The lesson builds a practice replica
first; this one is for finance.

TODO (task replica_query): build a streaming replica of Gridpay's server in `/tmp/replica`, with a replication slot named
reports_replica, start it on port 5433 with its log in replica.log, and query it.

TODO (task standby_feedback): long reports on the replica are cancelled by conflicts with recovery. Let the replica tell
the primary which rows its queries still need (hot_standby_feedback), and make sure the setting is in force.
