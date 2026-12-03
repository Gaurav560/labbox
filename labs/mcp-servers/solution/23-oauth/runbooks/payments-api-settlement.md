# payments-api: settlement batch stuck

Written by the payments team after INC-1990.

1. Check the bank's settlement API status page first. A 503 there is not ours to fix.
2. Never restart the batch while it is running: payouts could be sent twice.
3. If the bank is down for more than an hour, email the shops (template: payouts-late).
