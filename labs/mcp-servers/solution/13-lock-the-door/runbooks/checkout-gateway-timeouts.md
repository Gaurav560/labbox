# checkout: card gateway timeouts

Written by the payments team after INC-2002.

1. Compare the gateway connection pool size with the last deploy's settings.
2. If the pool shrank, roll back the deploy (rollback_deploy) before debugging.
3. Ask the bank's operations desk whether one region is slow.
